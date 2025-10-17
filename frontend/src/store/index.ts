import { configureStore } from '@reduxjs/toolkit';
import authSlice from './slices/authSlice';
import marketSlice from './slices/marketSlice';
import strategySlice from './slices/strategySlice';
import backtestSlice from './slices/backtestSlice';
import portfolioSlice from './slices/portfolioSlice';
import dashboardSlice from './slices/dashboardSlice';

export const store = configureStore({
  reducer: {
    auth: authSlice,
    market: marketSlice,
    strategy: strategySlice,
    backtest: backtestSlice,
    portfolio: portfolioSlice,
    dashboard: dashboardSlice,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware({
      serializableCheck: {
        ignoredActions: ['persist/PERSIST'],
      },
    }),
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;