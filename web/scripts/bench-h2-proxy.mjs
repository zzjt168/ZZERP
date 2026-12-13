// 本机 HTTP/2 + TLS 仿真前端：把 web/dist 当 /web/ 静态站（gzip + 与线上一致的缓存头），其余路径反代到后端。
// 为什么要它：后端自带的 :8765 是 HTTP/1.0 无 keep-alive，请求数多的包策略会被量得比线上（nginx HTTP/2）差，
// 对比「分包 / 预加载」类改动必须在 HTTP/2 下量。
// 用法：node scripts/bench-h2-proxy.mjs --dist dist --api http://127.0.0.1:8790 --port 8443
//   再：BASE=https://127.0.0.1:8443/web node scripts/bench-speed.mjs https://127.0.0.1:8443/web
// 自签证书写到 /tmp（不进仓库）；只用于本机测量。
import http2 from 'node:http2';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { execFileSync } from 'node:child_process';

const arg = (k, d) => {
  const i = process.argv.indexOf('--' + k);
  return i > 0 ? process.argv[i + 1] : d;
};
const dist = path.resolve(arg('dist', 'dist'));
const api = new URL(arg('api', 'http://127.0.0.1:8790'));
const port = Number(arg('port', 8443));
const certDir = '/tmp/zz-bench-cert';
if (!fs.existsSync(certDir + '/key.pem')) {
  fs.mkdirSync(certDir, { recursive: true });
  execFileSync('openssl', ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', certDir + '/key.pem', '-out', certDir + '/cert.pem', '-days', '30', '-subj', '/CN=localhost'], { stdio: 'ignore' });
}
const MIME = { '.js': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.html': 'text/html; charset=utf-8', '.png': 'image/png', '.webmanifest': 'application/manifest+json', '.json': 'application/json', '.svg': 'image/svg+xml' };
const gz = new Map();

const server = http2.createSecureServer({ key: fs.readFileSync(certDir + '/key.pem'), cert: fs.readFileSync(certDir + '/cert.pem'), allowHTTP1: true });
server.on('request', (req, res) => {
  const url = new URL(req.url, 'https://x');
  if (url.pathname.startsWith('/web/')) {
    const rel = decodeURIComponent(url.pathname.slice(5));
    let file = path.join(dist, rel);
    if (!rel || !fs.existsSync(file) || fs.statSync(file).isDirectory()) file = path.extname(rel) ? '' : path.join(dist, 'index.html');
    if (!file || !file.startsWith(dist) || !fs.existsSync(file)) {
      res.writeHead(404);
      return res.end();
    }
    const ext = path.extname(file);
    const immutable = rel.startsWith('assets/');
    const headers = { 'content-type': MIME[ext] || 'application/octet-stream', 'cache-control': immutable ? 'public, max-age=31536000, immutable' : 'no-cache' };
    let body = fs.readFileSync(file);
    if (/gzip/.test(req.headers['accept-encoding'] || '') && ['.js', '.css', '.html', '.webmanifest', '.json', '.svg'].includes(ext)) {
      const key = file + ':' + fs.statSync(file).mtimeMs;
      if (!gz.has(key)) gz.set(key, zlib.gzipSync(body, { level: 6 }));
      body = gz.get(key);
      headers['content-encoding'] = 'gzip';
    }
    headers['content-length'] = body.length;
    res.writeHead(200, headers);
    return res.end(body);
  }
  const headers = { ...req.headers, host: api.host };
  for (const h of Object.keys(headers)) if (h.startsWith(':')) delete headers[h];
  const up = http.request({ host: api.hostname, port: api.port, method: req.method, path: req.url, headers }, (r) => {
    const h = { ...r.headers };
    delete h.connection;
    delete h['transfer-encoding'];
    res.writeHead(r.statusCode, h);
    r.pipe(res);
  });
  up.on('error', () => {
    res.writeHead(502);
    res.end();
  });
  req.pipe(up);
});
server.listen(port, () => console.log(`h2 proxy https://127.0.0.1:${port}/web/  dist=${dist}  api=${api.origin}`));
