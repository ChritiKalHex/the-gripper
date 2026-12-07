import { defineConfig } from 'vite';
// base './' = relative asset paths, so the build works under Viam's /machine/<id>/ URL.
export default defineConfig({ base: './' });
