const { spawn } = require('child_process');
const path = require('path');
const http = require('http');
const fs = require('fs');

let backendProcess = null;

function getBackendDir() {
  const { app } = require('electron');
  if (app.isPackaged) {
    return path.join(process.resourcesPath, 'backend');
  }
  return path.join(__dirname, '..', 'backend');
}

function getPythonExecutable() {
  const backendDir = getBackendDir();
  const bundled = path.join(backendDir, 'python', 'python.exe');
  if (fs.existsSync(bundled)) return bundled;

  const venvPython = path.join(backendDir, 'venv', 'Scripts', 'python.exe');
  if (fs.existsSync(venvPython)) return venvPython;

  return 'python';
}

function waitForHealth(maxAttempts = 30, intervalMs = 500) {
  return new Promise((resolve, reject) => {
    let attempts = 0;
    const check = () => {
      attempts += 1;
      const req = http.get('http://127.0.0.1:8000/api/health', (res) => {
        if (res.statusCode === 200) {
          resolve(true);
        } else if (attempts >= maxAttempts) {
          reject(new Error('Backend health check failed'));
        } else {
          setTimeout(check, intervalMs);
        }
      });
      req.on('error', () => {
        if (attempts >= maxAttempts) {
          reject(new Error('Backend did not start in time'));
        } else {
          setTimeout(check, intervalMs);
        }
      });
      req.setTimeout(2000, () => {
        req.destroy();
        if (attempts >= maxAttempts) reject(new Error('Backend timeout'));
        else setTimeout(check, intervalMs);
      });
    };
    check();
  });
}

function getBackendEnv() {
  const tessPaths = [
    'C:\\Program Files\\Tesseract-OCR',
    'C:\\Program Files (x86)\\Tesseract-OCR',
  ];
  const pathParts = [...tessPaths, process.env.PATH || ''];
  const tessExe = path.join(tessPaths[0], 'tesseract.exe');
  const tessData = path.join(tessPaths[0], 'tessdata');

  const env = {
    ...process.env,
    PYTHONUNBUFFERED: '1',
    PATH: pathParts.join(';'),
  };

  if (fs.existsSync(tessExe)) {
    env.TESSERACT_CMD = tessExe;
    env.TESSDATA_PREFIX = tessData;
  }

  return env;
}

function checkHealthOnce() {
  return new Promise((resolve) => {
    const req = http.get('http://127.0.0.1:8000/api/health', (res) => {
      resolve(res.statusCode === 200);
    });
    req.on('error', () => resolve(false));
    req.setTimeout(2000, () => {
      req.destroy();
      resolve(false);
    });
  });
}

function startBackend() {
  if (backendProcess) return waitForHealth();

  return checkHealthOnce().then((alreadyUp) => {
    if (alreadyUp) return true;

    const backendDir = getBackendDir();
    const python = getPythonExecutable();

    backendProcess = spawn(
      python,
      ['-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8000'],
      {
        cwd: backendDir,
        stdio: 'pipe',
        windowsHide: true,
        env: getBackendEnv(),
      }
    );

    backendProcess.stdout?.on('data', (d) => console.log('[backend]', d.toString()));
    backendProcess.stderr?.on('data', (d) => console.error('[backend]', d.toString()));
    backendProcess.on('exit', (code) => {
      console.log('[backend] exited with code', code);
      backendProcess = null;
    });

    return waitForHealth();
  });
}

function stopBackend() {
  if (backendProcess) {
    backendProcess.kill('SIGTERM');
    backendProcess = null;
  }
}

module.exports = { startBackend, stopBackend, getBackendDir };
