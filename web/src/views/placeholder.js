import { defineComponent, h } from 'vue';

/** 占位页：组件 name 必须等于路由 cacheName，keep-alive include 才能命中 */
export function makePlaceholder(name, title) {
  return defineComponent({
    name,
    setup() {
      return () =>
        h('div', { class: 'zz-page zz-soon' }, [
          h('h2', { class: 'zz-page-title' }, title),
          h('p', { class: 'zz-soon-tag' }, '即将上线'),
          h('p', { class: 'zz-page-hint' }, '该模块正在迁移到新版，暂请使用旧版页面。'),
        ]);
    },
  });
}
