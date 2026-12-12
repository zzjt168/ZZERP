import { defineComponent } from 'vue';

/** 旧版内嵌页的路由占位：真正的 iframe 由 Layout 里的 LegacyHost 常驻托管（切标签不重载），这里什么都不渲染 */
export default defineComponent({ name: 'LegacyStub', render: () => null });
