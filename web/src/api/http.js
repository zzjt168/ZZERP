import axios from 'axios';

const TOKEN_KEY = 'zezong_token';

const http = axios.create({ baseURL: '/', timeout: 30000 });

http.interceptors.request.use((cfg) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) cfg.headers['X-Zezong-Token'] = token;
  return cfg;
});

http.interceptors.response.use((res) => res.data);

export default http;
