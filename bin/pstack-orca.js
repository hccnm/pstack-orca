#!/usr/bin/env node
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const script = path.join(__dirname, '..', 'orca', 'npm_install.py');
const result = spawnSync('python3', [script, ...process.argv.slice(2)], { stdio: 'inherit' });
if (result.error) console.error('Cannot start python3:', result.error.message);
process.exitCode = result.status ?? 1;
