import test from 'node:test';
import assert from 'node:assert/strict';
import { A2HS_SNOOZE_MS, detectPlatform, guideSteps, isStandalone, shouldShowGuide } from './a2hs.js';

test('detectPlatform：iPhone / iPad / iPadOS(Mac UA + 触点) → ios；Android；其余 other', () => {
  assert.equal(detectPlatform('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)'), 'ios');
  assert.equal(detectPlatform('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X)'), 'ios');
  assert.equal(detectPlatform('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', 5), 'ios');
  assert.equal(detectPlatform('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', 0), 'other');
  assert.equal(detectPlatform('Mozilla/5.0 (Linux; Android 14; Pixel 8)'), 'android');
  assert.equal(detectPlatform(''), 'other');
});

test('isStandalone：navigator.standalone 或 display-mode: standalone', () => {
  assert.equal(isStandalone({ navigator: { standalone: true } }), true);
  assert.equal(isStandalone({ navigator: {}, matchMedia: () => ({ matches: true }) }), true);
  assert.equal(isStandalone({ navigator: {}, matchMedia: () => ({ matches: false }) }), false);
  assert.equal(isStandalone(undefined), false);
});

test('shouldShowGuide：窄屏 + 非独立窗口 + 不在 14 天免打扰期', () => {
  const now = 1_000_000_000;
  assert.equal(shouldShowGuide({ narrow: true, standalone: false, dismissedAt: 0, now }), true);
  assert.equal(shouldShowGuide({ narrow: false, standalone: false, dismissedAt: 0, now }), false);
  assert.equal(shouldShowGuide({ narrow: true, standalone: true, dismissedAt: 0, now }), false);
  assert.equal(shouldShowGuide({ narrow: true, standalone: false, dismissedAt: now - 1000, now }), false);
  assert.equal(shouldShowGuide({ narrow: true, standalone: false, dismissedAt: now - A2HS_SNOOZE_MS - 1, now }), true);
});

test('guideSteps：iOS 三步手动；Android 能弹系统框就一步', () => {
  assert.equal(guideSteps('ios').length, 3);
  assert.match(guideSteps('ios')[2], /添加到主屏幕/);
  assert.equal(guideSteps('android', true).length, 1);
  assert.equal(guideSteps('android', false).length, 2);
});
