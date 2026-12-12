import { defineComponent, h, ref } from 'vue';
import { ElInput } from 'element-plus';

/** 占位页：组件 name 必须等于路由 cacheName，keep-alive include 才能命中 */
export function makePlaceholder(name, title) {
  return defineComponent({
    name,
    setup() {
      const note = ref('');
      return () =>
        h('div', { class: 'zz-page' }, [
          h('h2', { class: 'zz-page-title' }, title),
          h('p', { class: 'zz-page-hint' }, '占位页，业务内容待迁移。下方输入框用于验证标签切换后状态保留（keep-alive）。'),
          h(ElInput, {
            modelValue: note.value,
            'onUpdate:modelValue': (v) => (note.value = v),
            placeholder: '缓存测试：输入后切换标签再回来',
            style: 'width: 280px',
          }),
        ]);
    },
  });
}
