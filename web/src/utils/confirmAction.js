import { ElMessageBox } from 'element-plus';
import { buildConfirmOptions } from './confirm';

/**
 * 统一确认框：确定 → true，取消/关闭/ESC → false。危险操作（删除、弃审、放弃修改）都走这里。
 * confirmAction({ message, title?, confirmText?, danger? })
 */
export async function confirmAction({ message, ...opts } = {}) {
  const { title, options } = buildConfirmOptions(opts);
  try {
    await ElMessageBox.confirm(message, title, options);
    return true;
  } catch (_) {
    return false;
  }
}
