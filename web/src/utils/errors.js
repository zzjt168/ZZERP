// 把 axios 错误 / 业务错误统一翻成给人看的一句话（纯函数）。
// 后端业务错误是 HTTP 200 + {ok:false,error}，由各 api 模块 unwrap 成 Error，这里只管 HTTP 层。

const isText = (v) => typeof v === 'string' && v.trim() !== '';

/** 后端 JSON 里的 error 字段原文；非 JSON（如网关 HTML）不采用 */
export function backendError(data) {
  if (data && typeof data === 'object' && isText(data.error)) return data.error.trim();
  return '';
}

/**
 * @returns {{message:string, kind:string, status:number}}
 * kind: network | timeout | auth | forbidden | notfound | server | client | business
 */
export function describeError(err) {
  if (!err) return { message: '操作失败', kind: 'business', status: 0 };
  const res = err.response;
  const status = Number((res && res.status) || err.status || 0);
  if (!res) {
    if (err.isAxiosError || err.request || err.code) {
      if (err.code === 'ECONNABORTED' || err.code === 'ETIMEDOUT' || /timeout/i.test(String(err.message))) {
        return { message: '请求超时，请稍后重试', kind: 'timeout', status: 0 };
      }
      return { message: '网络异常，请检查网络连接后重试', kind: 'network', status: 0 };
    }
    // 业务层抛出的普通 Error（unwrap 后的 ok:false）
    const m = isText(err.message) ? err.message : isText(err) ? err : '';
    return { message: m || '操作失败', kind: 'business', status: Number(err.status || 0) };
  }
  const text = backendError(res.data);
  if (status === 401) return { message: '登录已过期，请重新登录', kind: 'auth', status };
  if (status === 403) return { message: text || '没有权限执行该操作', kind: 'forbidden', status };
  if (status === 404) return { message: text || '请求的接口不存在（404）', kind: 'notfound', status };
  if (status >= 500) return { message: text || `服务器开小差了，请稍后重试（HTTP ${status}）`, kind: 'server', status };
  return { message: text || `请求失败（HTTP ${status}）`, kind: 'client', status };
}

/** 前端取消类 reject（ElMessageBox 的 'cancel'/'close'、业务 cancelled）不应当弹错误 */
export function isCancel(e) {
  return e === 'cancel' || e === 'close' || !!(e && e.cancelled);
}
