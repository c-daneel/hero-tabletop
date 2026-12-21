import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { defineConfig, type Plugin } from 'vite';

function computeModelHashes(): Record<string, string> {
  const hashes: Record<string, string> = {};
  const modelsRoot = path.resolve(__dirname, 'public', 'models');
  if (!fs.existsSync(modelsRoot)) return hashes;

  const walk = (dir: string, relPrefix: string) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const fullPath = path.join(dir, entry.name);
      const relPath = relPrefix ? `${relPrefix}/${entry.name}` : entry.name;
      if (entry.isDirectory()) {
        walk(fullPath, relPath);
      } else if (entry.name.endsWith('.glb')) {
        const digest = crypto.createHash('sha256').update(fs.readFileSync(fullPath)).digest('hex').slice(0, 10);
        hashes[`./models/${relPath}`] = digest;
      }
    }
  };
  walk(modelsRoot, '');
  return hashes;
}

function noStoreDevGlbPlugin(): Plugin {
  return {
    name: 'no-store-dev-glb',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.url && req.url.includes('.glb')) {
          res.setHeader('Cache-Control', 'no-store');
        }
        next();
      });
    },
  };
}

export default defineConfig({
  base: './',
  plugins: [noStoreDevGlbPlugin()],
  define: {
    __MODEL_HASHES__: JSON.stringify(computeModelHashes()),
  },
  server: {
    port: 5173,
    strictPort: true,
  },
  build: {
    target: 'es2022',
    sourcemap: false,
  },
});
