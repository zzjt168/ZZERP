import http from './http';

export const fetchLoginChoices = () => http.get('/api/users', { silent: true });
export const login = (user, password) => http.post('/api/login', { user, password }, { silent: true });
export const fetchMe = () => http.get('/api/me', { silent: true, timeout: 10000 });
