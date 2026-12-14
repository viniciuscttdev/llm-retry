const vscode = require('vscode');
const http = require('node:http');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { createHash, randomUUID } = require('node:crypto');
const { spawn } = require('node:child_process');

function control(command) {
  return new Promise((resolve, reject) => {
    const request = http.request({
      host: '127.0.0.1', port: 18766, path: '/control',
      method: command ? 'POST' : 'GET', timeout: 1500,
      headers: command ? { 'X-LLM-Control': command } : {},
    }, response => {
      let body = '';
      response.setEncoding('utf8');
      response.on('data', chunk => { body += chunk; });
      response.on('end', () => {
        try {
          const state = JSON.parse(body).state;
          if (!['play', 'pause', 'stop'].includes(state)) throw Error('Resposta inválida');
          resolve(state);
        } catch (error) { reject(error); }
      });
    });
    request.on('error', reject);
    request.on('timeout', () => request.destroy(Error('Serviço local indisponível')));
    request.end();
  });
}

async function ensureServer(context) {
  try { return await control(); } catch {}
  const child = spawn('/usr/bin/python3', [context.asAbsolutePath('proxy.py')], {
    detached: true, stdio: 'ignore',
  });
  child.on('error', () => {});
  child.unref();
  for (let attempt = 0; attempt < 20; attempt++) {
    await new Promise(resolve => setTimeout(resolve, 200));
    try { return await control(); } catch {}
  }
  throw Error('Não foi possível iniciar o serviço local de retry.');
}

const userDir = path.join(os.homedir(), 'Library', 'Application Support', 'Code', 'User');
const routesFile = path.join(userDir, 'llm-retry-routes.json');
const localBase = 'http://127.0.0.1:18767/';
const publicNim = 'https://integrate.api.nvidia.com/v1/chat/completions';

async function atomicWrite(file, content) {
  const temporary = file + '.' + randomUUID();
  try {
    await fs.writeFile(temporary, content, { flag: 'wx', mode: 0o600 });
    await fs.rename(temporary, file);
  } finally {
    await fs.rm(temporary, { force: true });
  }
}

async function configureModels() {
  const file = path.join(userDir, 'chatLanguageModels.json');
  const original = await fs.readFile(file, 'utf8');
  const groups = JSON.parse(original);
  let routes;
  try { routes = JSON.parse(await fs.readFile(routesFile, 'utf8')); }
  catch (error) { if (error.code !== 'ENOENT') throw error; routes = {}; }
  const models = groups.filter(group => group.vendor === 'customendpoint' && group.apiType === 'chat-completions')
    .flatMap(group => group.models || []);
  let count = 0;
  for (const model of models) {
    let address = model.url;
    if (typeof address !== 'string') continue;
    if (address.startsWith(localBase)) continue;
    if (model.id === 'moonshotai/kimi-k3.1-pro' &&
        [18763, 18764].some(port => address === 'http://127.0.0.1:' + port + '/v1/chat/completions')) {
      address = publicNim;
    }
    const previousBase = ['http://127.0.0.1:18765/', 'http://127.0.0.1:18766/']
      .find(base => address.startsWith(base));
    if (previousBase) {
      address = routes[address.slice(previousBase.length).split('/')[0]];
      if (typeof address !== 'string') continue;
    }
    const url = new URL(address);
    if (url.protocol !== 'https:' || !/(^|\.)nvidia\.com$/.test(url.hostname) ||
        url.username || url.password || url.search || url.hash) continue;
    const key = createHash('sha256').update(address).digest('hex');
    routes[key] = address;
    model.url = localBase + key + '/v1/chat/completions';
    count++;
  }
  if (!count) return;
  try { await fs.writeFile(file + '.before-llm-retry', original, { flag: 'wx', mode: 0o600 }); }
  catch (error) { if (error.code !== 'EEXIST') throw error; }
  if (await fs.readFile(file, 'utf8') !== original) throw Error('O perfil mudou durante a atualização.');
  await atomicWrite(routesFile, JSON.stringify(routes, null, 2));
  if (await fs.readFile(file, 'utf8') !== original) throw Error('O perfil mudou durante a atualização.');
  await atomicWrite(file, JSON.stringify(groups, null, 2) + '\n');
}

function activate(context) {
  const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 50);
  status.command = 'llmRetry.controls';
  status.tooltip = 'Controles de retry dos modelos NVIDIA';
  const icons = { play: 'play', pause: 'debug-pause', stop: 'debug-stop' };
  const labels = { play: 'Ativo', pause: 'Pausado', stop: 'Parado' };
  const show = state => {
    status.text = state ? '$(' + icons[state] + ') LLM Retry: ' + labels[state] : '$(warning) LLM Retry';
    status.show();
  };

  const buttons = [['$(play) Play', 'play'], ['$(debug-pause) Pause', 'pause'], ['$(debug-stop) Stop', 'stop']];
  const command = vscode.commands.registerCommand('llmRetry.controls', async () => {
    try {
      await ensureServer(context);
      await configureModels();
      const choice = await vscode.window.showQuickPick(
        buttons.map(([label, state]) => ({ label, state })),
        { placeHolder: 'Extended Retry · NVIDIA' },
      );
      if (choice) show(await control(choice.state));
    } catch (error) { vscode.window.showErrorMessage(error.message); }
  });
  const timer = setInterval(() => control().then(show).catch(() => show()), 3000);
  context.subscriptions.push(status, command, { dispose: () => clearInterval(timer) });
  ensureServer(context).then(async state => {
    await configureModels();
    show(state);
  }).catch(error => {
    show();
    status.tooltip = error.message;
  });
}

module.exports = { activate };
