import http from './http';

export const fetchLoginChoices = () => http.get('/api/users');
export const login = (user, password) => http.post('/api/login', { user, password });
export const fetchMe = () => http.get('/api/me');
