// 危险操作确认框的统一入参（纯函数，便于单测）；真正弹框见 utils/confirmAction.js
export function buildConfirmOptions({
  title = '请确认',
  confirmText,
  cancelText = '取消',
  danger = false,
  type = 'warning',
  html = false,
} = {}) {
  return {
    title,
    options: {
      type,
      confirmButtonText: confirmText || (danger ? '删除' : '确定'),
      cancelButtonText: cancelText,
      confirmButtonClass: danger ? 'el-button--danger' : '',
      closeOnClickModal: false,
      dangerouslyUseHTMLString: html,
      autofocus: false,
    },
  };
}
