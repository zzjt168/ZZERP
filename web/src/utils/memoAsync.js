/**
 * 异步函数的短时缓存：TTL 内复用上次结果，进行中的请求合并成一个；失败不缓存。
 * 用于「几乎不变、每开一个页签都重取」的下拉数据（仓库名等）。写操作后调 `.reset()` 立刻失效。
 */
export function memoAsync(fn, ttlMs, now = Date.now) {
  let at = 0;
  let val;
  let has = false;
  let inflight = null;
  const wrapped = (...args) => {
    if (has && now() - at < ttlMs) return Promise.resolve(val);
    if (inflight) return inflight;
    const p = Promise.resolve(fn(...args)).then(
      (v) => {
        if (inflight === p) {
          val = v;
          has = true;
          at = now();
          inflight = null;
        }
        return v;
      },
      (e) => {
        if (inflight === p) inflight = null;
        throw e;
      },
    );
    inflight = p;
    return p;
  };
  wrapped.reset = () => {
    has = false;
    val = undefined;
    inflight = null;
  };
  return wrapped;
}
