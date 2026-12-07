import asyncio
from typing import Any, ClassVar, Dict, Mapping, Optional, Sequence, Tuple

from typing_extensions import Self
from viam.components.generic import Generic
from viam.proto.app.robot import ComponentConfig
from viam.proto.common import Geometry, ResourceName
from viam.resource.base import ResourceBase
from viam.resource.easy_resource import EasyResource
from viam.resource.types import Model, ModelFamily
from viam.utils import ValueTypes, struct_to_dict

import os

from . import dispatch
from .esp_link import EspLink
from .potcal import PotCalibration


class SerialBridge(Generic, EasyResource):
    # To enable debug-level logging, either run viam-server with the --debug option,
    # or configure your resource/machine to display debug logs.
    MODEL: ClassVar[Model] = Model(
        ModelFamily("the-grippers", "gripper-serial-module"), "serial-bridge"
    )

    link: Optional[EspLink] = None
    cal: Optional[PotCalibration] = None
    role: str = "arm"
    num_valves: int = 3
    allow_raw: bool = False
    drinks: Sequence[str] = ()

    @classmethod
    def new(
        cls, config: ComponentConfig, dependencies: Mapping[ResourceName, ResourceBase]
    ) -> Self:
        """Creates the resource and opens its serial link.

        Current Viam SDKs REBUILD a resource on every config change (calling close() on the old one first),
        so all setup lives here; there is no separate reconfigure step.
        """
        self = super().new(config, dependencies)
        attrs = struct_to_dict(config.attributes)
        self.role = attrs["role"]
        self.drinks = [str(d) for d in attrs.get("drinks", [])]
        self.num_valves = int(attrs.get("num_valves", len(self.drinks) or 3))
        self.allow_raw = bool(attrs.get("allow_raw", False))
        if self.role == "arm":                  # pot calibration survives restarts (VIAM_MODULE_DATA is a persistent dir)
            self.cal = PotCalibration(os.path.join(os.environ.get("VIAM_MODULE_DATA", "."), "pot-calibration.json"))
        self.link = EspLink(role=self.role, port=attrs.get("port"), logger=self.logger)
        self.link.start()                       # connects in the background; see get_status for progress
        return self

    @classmethod
    def validate_config(
        cls, config: ComponentConfig
    ) -> Tuple[Sequence[str], Sequence[str]]:
        """Attributes: role ('arm' | 'dispenser', required); port, drinks, num_valves, allow_raw (optional)."""
        attrs = struct_to_dict(config.attributes)
        if attrs.get("role") not in ("arm", "dispenser"):
            raise Exception("attribute 'role' is required and must be 'arm' or 'dispenser'")
        if "port" in attrs and not isinstance(attrs["port"], str):
            raise Exception("attribute 'port' must be a string like /dev/serial/by-id/usb-...")
        if "drinks" in attrs and not isinstance(attrs["drinks"], list):
            raise Exception("attribute 'drinks' must be a list of names, one per valve")
        return [], []                           # no dependencies on other Viam resources

    async def do_command(
        self,
        command: Mapping[str, ValueTypes],
        *,
        timeout: Optional[float] = None,
        **kwargs,
    ) -> Mapping[str, ValueTypes]:
        if self.link is None:
            return {"ok": False, "error": "resource is closed"}
        # Serial I/O can block for a few hundred ms, so keep it off Viam's event loop.
        return await asyncio.to_thread(
            dispatch.handle, self.link, self.role, command,
            num_valves=self.num_valves, allow_raw=self.allow_raw, drinks=self.drinks, cal=self.cal,
        )

    async def get_status(
        self, *, timeout: Optional[float] = None, **kwargs
    ) -> Mapping[str, ValueTypes]:
        """Connection state + the latest telemetry (same data as the 'status' command)."""
        if self.link is None:
            return {"connected": False, "last_error": "resource is closed"}
        return {**self.link.status(), "drinks": list(self.drinks)}

    async def get_geometries(
        self, *, extra: Optional[Dict[str, Any]] = None, timeout: Optional[float] = None
    ) -> Sequence[Geometry]:
        return []                               # this resource has no physical shape to report

    # Viam calls stop() on anything that moves, and before rebuilding/removing it.
    async def stop(
        self, *, extra: Optional[Mapping[str, Any]] = None, timeout: Optional[float] = None, **kwargs
    ) -> None:
        if self.link is not None:
            await asyncio.to_thread(self.link.stop_all)

    async def close(self):
        link, self.link = self.link, None
        if link is not None:
            await asyncio.to_thread(link.shutdown)   # sends STOP / CLOSEALL, then releases the port