import { setupServer } from 'msw/node';

/** The MSW server shared by every unit test. Add per-test handlers with `server.use(...)`. */
export const server = setupServer();
