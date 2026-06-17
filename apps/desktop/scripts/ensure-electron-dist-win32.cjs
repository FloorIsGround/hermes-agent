/**
 * ensure-electron-dist-win32.cjs
 *
 * On Windows with npm workspaces, `electron` may be installed in
 * `apps/desktop/node_modules/electron/` instead of the workspace root
 * `node_modules/electron/`.  The `build.electronDist` setting in
 * package.json points to `../../node_modules/electron/dist` (root), so
 * electron-builder fails with "The specified electronDist does not exist"
 * when the binary is only in the app-local directory.
 *
 * This script creates a Windows directory junction from the expected root
 * path to the actual app-local path when:
 *   - The platform is Windows
 *   - The app-local electron dist contains the binary
 *   - The root-level electron dist does NOT contain the binary
 *
 * The junction survives `npm install` (unlike a manual symlink created
 * outside the build pipeline) because this runs as part of `prebuilder`
 * before every `electron-builder` invocation.
 *
 * Idempotent: no-ops when the junction already exists and points to the
 * right place, or when the root already has the binary.
 */

'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { execSync } = require('node:child_process');

// Only relevant on Windows
if (process.platform !== 'win32') {
  process.exit(0);
}

const desktopDir = path.resolve(__dirname, '..');
const projectRoot = path.resolve(desktopDir, '..', '..');

// Paths to check
const appLocalElectron = path.join(
  desktopDir, 'node_modules', 'electron', 'dist',
);
const rootElectron = path.join(
  projectRoot, 'node_modules', 'electron', 'dist',
);

// The binary name differs per platform, but this script only runs on Windows
const binaryName = 'electron.exe';

function hasBinary(dir) {
  try {
    return fs.statSync(path.join(dir, binaryName)).isFile();
  } catch {
    return false;
  }
}

// Already fine — root has the binary
if (hasBinary(rootElectron)) {
  process.exit(0);
}

// App-local doesn't have it either — nothing to symlink
if (!hasBinary(appLocalElectron)) {
  console.log(
    '[ensure-electron-dist] skipped: electron binary not found in app-local dist',
  );
  process.exit(0);
}

// Root node_modules/electron exists but is missing the dist — remove it so we
// can create a junction (mklink /D fails if the target already exists)
const rootElectronDir = path.join(projectRoot, 'node_modules', 'electron');
if (fs.existsSync(rootElectronDir)) {
  const stat = fs.lstatSync(rootElectronDir);
  if (stat.isSymbolicLink() || stat.isDirectory()) {
    // Check if it's a broken/empty dir or a junction pointing elsewhere
    const hasDist = fs.existsSync(path.join(rootElectronDir, 'dist', binaryName));
    if (!hasDist) {
      try {
        fs.rmSync(rootElectronDir, { recursive: true, force: true });
      } catch (err) {
        console.warn(
          `[ensure-electron-dist] warning: could not remove ${rootElectronDir}: ${err.message}`,
        );
        process.exit(0);
      }
    } else {
      // Root has a dist with the binary — we're good
      process.exit(0);
    }
  }
}

// Create the junction: node_modules/electron -> apps/desktop/node_modules/electron
const junctionTarget = path.join(desktopDir, 'node_modules', 'electron');
try {
  execSync(
    `cmd.exe /c mklink /D "${rootElectronDir}" "${junctionTarget}"`,
    { stdio: 'pipe' },
  );
  console.log(
    `[ensure-electron-dist] created junction: ${rootElectronDir} -> ${junctionTarget}`,
  );
} catch (err) {
  console.warn(
    `[ensure-electron-dist] warning: failed to create junction: ${err.message}`,
  );
}
