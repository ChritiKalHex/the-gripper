import asyncio

from viam.module.module import Module

from models.teleop import Teleop

from models.serial_bridge import SerialBridge as SerialBridgeModel  # noqa: F401

from models.vision import AprilTagVision  # noqa: F401

if __name__ == "__main__":
    asyncio.run(Module.run_from_registry())
