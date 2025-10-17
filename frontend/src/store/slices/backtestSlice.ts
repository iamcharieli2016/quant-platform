import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { apiService } from '../../services/api';
import { RootState } from '../index';

interface Backtest {
  id: number;
  name: string;
  strategy_id: number;
  strategy_name: string;
  start_date: string;
  end_date: string;
  initial_capital: number;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'stopped';
  progress: number;
  created_at: string;
  completed_at?: string;
  results?: {
    total_return: number;
    annual_return: number;
    sharpe_ratio: number;
    max_drawdown: number;
    win_rate: number;
    total_trades: number;
    profit_factor: number;
    equity_curve: Array<{ date: string; value: number }>;
    trades: Array<any>;
  };
}

interface Strategy {
  id: number;
  name: string;
  type: string;
}

interface BacktestState {
  backtests: Backtest[];
  strategies: Strategy[];
  currentBacktest: Backtest | null;
  loading: boolean;
  error: string | null;
}

const initialState: BacktestState = {
  backtests: [],
  strategies: [],
  currentBacktest: null,
  loading: false,
  error: null,
};

// Async thunks
export const fetchBacktests = createAsyncThunk(
  'backtests/fetchBacktests',
  async (params?: any) => {
    const response = await apiService.getBacktests(params);
    return response.data.data;
  }
);

export const fetchBacktest = createAsyncThunk(
  'backtests/fetchBacktest',
  async (id: number) => {
    const response = await apiService.getBacktest(id);
    return response.data.data;
  }
);

export const createBacktest = createAsyncThunk(
  'backtests/createBacktest',
  async (backtestData: any) => {
    const response = await apiService.createBacktest(backtestData);
    return response.data.data;
  }
);

export const deleteBacktest = createAsyncThunk(
  'backtests/deleteBacktest',
  async (id: number) => {
    await apiService.deleteBacktest(id);
    return id;
  }
);

export const stopBacktest = createAsyncThunk(
  'backtests/stopBacktest',
  async (id: number) => {
    const response = await apiService.stopBacktest(id);
    return response.data.data;
  }
);

export const fetchStrategies = createAsyncThunk(
  'backtests/fetchStrategies',
  async () => {
    const response = await apiService.getStrategies();
    return response.data.data;
  }
);

const backtestSlice = createSlice({
  name: 'backtests',
  initialState,
  reducers: {
    clearError: (state) => {
      state.error = null;
    },
    setCurrentBacktest: (state, action: PayloadAction<Backtest | null>) => {
      state.currentBacktest = action.payload;
    },
    updateBacktestProgress: (state, action: PayloadAction<{ id: number; progress: number }>) => {
      const backtest = state.backtests.find(b => b.id === action.payload.id);
      if (backtest) {
        backtest.progress = action.payload.progress;
      }
      if (state.currentBacktest?.id === action.payload.id) {
        state.currentBacktest.progress = action.payload.progress;
      }
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch backtests
      .addCase(fetchBacktests.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchBacktests.fulfilled, (state, action) => {
        state.loading = false;
        state.backtests = action.payload;
      })
      .addCase(fetchBacktests.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取回测列表失败';
      })
      // Fetch single backtest
      .addCase(fetchBacktest.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchBacktest.fulfilled, (state, action) => {
        state.loading = false;
        state.currentBacktest = action.payload;
      })
      .addCase(fetchBacktest.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取回测详情失败';
      })
      // Create backtest
      .addCase(createBacktest.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(createBacktest.fulfilled, (state, action) => {
        state.loading = false;
        state.backtests.unshift(action.payload);
      })
      .addCase(createBacktest.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '创建回测失败';
      })
      // Delete backtest
      .addCase(deleteBacktest.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(deleteBacktest.fulfilled, (state, action) => {
        state.loading = false;
        state.backtests = state.backtests.filter(b => b.id !== action.payload);
        if (state.currentBacktest?.id === action.payload) {
          state.currentBacktest = null;
        }
      })
      .addCase(deleteBacktest.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '删除回测失败';
      })
      // Stop backtest
      .addCase(stopBacktest.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(stopBacktest.fulfilled, (state, action) => {
        state.loading = false;
        const backtest = state.backtests.find(b => b.id === action.payload.id);
        if (backtest) {
          backtest.status = 'stopped';
          backtest.progress = 100;
        }
        if (state.currentBacktest?.id === action.payload.id) {
          state.currentBacktest.status = 'stopped';
          state.currentBacktest.progress = 100;
        }
      })
      .addCase(stopBacktest.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '停止回测失败';
      })
      // Fetch strategies
      .addCase(fetchStrategies.pending, (state) => {
        state.loading = true;
      })
      .addCase(fetchStrategies.fulfilled, (state, action) => {
        state.loading = false;
        state.strategies = action.payload;
      })
      .addCase(fetchStrategies.rejected, (state) => {
        state.loading = false;
      });
  },
});

export const { clearError, setCurrentBacktest, updateBacktestProgress } = backtestSlice.actions;

// Selectors
export const selectBacktests = (state: RootState) => state.backtest.backtests;
export const selectStrategies = (state: RootState) => state.backtest.strategies;
export const selectCurrentBacktest = (state: RootState) => state.backtest.currentBacktest;
export const selectBacktestsLoading = (state: RootState) => state.backtest.loading;
export const selectBacktestsError = (state: RootState) => state.backtest.error;

export default backtestSlice.reducer;