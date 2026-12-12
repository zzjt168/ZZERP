import { ElMessage } from 'element-plus';
import { describeError, isCancel } from './errors';

/** 统一错误提示：已在 axios 拦截器里弹过的（e.handled）、取消类的不再重复弹 */
export function notifyError(e, fallback = '操作失败') {
  if (!e || isCancel(e) || e.handled) return;
  const { message } = describeError(e);
  ElMessage.error({ message: message || fallback, grouping: true });
}

export const notifySuccess = (message) => ElMessage.success({ message, grouping: true });
