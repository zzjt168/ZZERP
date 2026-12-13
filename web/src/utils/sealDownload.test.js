import test from 'node:test';
import assert from 'node:assert/strict';
import { downloadHref, fileKind, hintFor, isIOS, isWeChat, useDownloadAttr, viewHref } from './sealDownload.js';

const IOS_SAFARI = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1';
const IOS_WECHAT = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.47(0x18002f2f) NetType/WIFI Language/zh_CN';
const BASE = '/api/download/tmppfr59lxk_%E5%B7%B2%E7%9B%96%E7%AB%A0_20261213_164630.png';

test('isWeChat / isIOS 识别', () => {
  assert.equal(isWeChat(IOS_WECHAT), true);
  assert.equal(isWeChat(IOS_SAFARI), false);
  assert.equal(isIOS(IOS_SAFARI), true);
  assert.equal(isIOS('Mozilla/5.0 (Macintosh; Intel Mac OS X)', 5), true);
  assert.equal(isIOS('Mozilla/5.0 (Macintosh; Intel Mac OS X)', 0), false);
});

test('downloadHref：Safari 走 attachment（只带 token）；微信改页内打开', () => {
  const safari = downloadHref({ baseUrl: BASE, token: 'a b', ua: IOS_SAFARI });
  assert.equal(safari, `${BASE}?token=a%20b`);
  assert.ok(!safari.includes('inline'));
  const wx = downloadHref({ baseUrl: BASE, token: 'tk', ua: IOS_WECHAT });
  assert.equal(wx, `${BASE}?token=tk&inline=1`);
});

test('downloadHref：链接已带 ? 时用 &；无 token 不拼', () => {
  assert.equal(downloadHref({ baseUrl: '/api/download/a.pdf?x=1', token: 't' }), '/api/download/a.pdf?x=1&token=t');
  assert.equal(downloadHref({ baseUrl: '/api/download/a.pdf' }), '/api/download/a.pdf');
});

test('viewHref 总是 inline=1', () => {
  assert.equal(viewHref({ baseUrl: BASE, token: 'tk' }), `${BASE}?token=tk&inline=1`);
  assert.equal(viewHref({ baseUrl: '/api/download/a.pdf' }), '/api/download/a.pdf?inline=1');
});

test('fileKind / useDownloadAttr / hintFor', () => {
  assert.equal(fileKind('x_已盖章.PNG'), 'image');
  assert.equal(fileKind('x.pdf'), 'pdf');
  assert.equal(fileKind('x.zip'), 'other');
  assert.equal(useDownloadAttr(IOS_WECHAT), false);
  assert.equal(useDownloadAttr(IOS_SAFARI), true);
  assert.match(hintFor(IOS_WECHAT, 'a.png'), /长按/);
  assert.equal(hintFor(IOS_SAFARI, 'a.png'), '');
});
