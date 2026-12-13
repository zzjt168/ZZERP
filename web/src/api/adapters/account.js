// 自助改密：表单校验（纯函数，可 node --test）+ 后端错误归类。
// 后端 POST /api/auth/change-password {old_password,new_password}（zezong/auth_passwords.change_own_password）：
// 200 {ok:true}；400 校验不过 / 未启用密码；403 旧密码不对；429 连错被限速（带 retry_after 秒）。

export const MIN_PASSWORD_LEN = 6;
export const MAX_PASSWORD_LEN = 64;

/** @returns {{ok:boolean, field:string, message:string}} field 指向出错的输入框：old | next | confirm */
export function validatePasswordForm(form) {
  const f = form || {};
  const oldPwd = String(f.old || '');
  const next = String(f.next || '').trim();
  const confirm = String(f.confirm || '').trim();
  if (!oldPwd) return { ok: false, field: 'old', message: '请输入旧密码' };
  if (next.length < MIN_PASSWORD_LEN) return { ok: false, field: 'next', message: `新密码至少 ${MIN_PASSWORD_LEN} 位` };
  if (next.length > MAX_PASSWORD_LEN) return { ok: false, field: 'next', message: `新密码最多 ${MAX_PASSWORD_LEN} 位` };
  if (next === oldPwd.trim()) return { ok: false, field: 'next', message: '新密码不能与旧密码相同' };
  if (confirm !== next) return { ok: false, field: 'confirm', message: '两次输入的新密码不一致' };
  return { ok: true, field: '', message: '' };
}

/** 把接口错误（http 拦截器已翻成 Error，带 status）归类成表单提示 */
export function passwordErrorField(e) {
  const status = Number((e && e.status) || 0);
  if (status === 403) return 'old';
  if (status === 429) return 'limit';
  return 'form';
}
