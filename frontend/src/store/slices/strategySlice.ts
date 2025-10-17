import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { apiService } from '../../services/api';
import { RootState } from '../index';

interface Strategy {
  id: number;
  name: string;
  description: string;
  type: string;
  code: string;
  parameters: Record<string, any>;
  status: 'active' | 'inactive' | 'running' | 'error';
  created_at: string;
  updated_at: string;
  performance_metrics?: {
    total_return: number;
    sharpe_ratio: number;
    max_drawdown: number;
  };
}

interface StrategyState {
  strategies: Strategy[];
  currentStrategy: Strategy | null;
  loading: boolean;
  error: string | null;
}

const initialState: StrategyState = {
  strategies: [],
  currentStrategy: null,
  loading: false,
  error: null,
};

// Async thunks
export const fetchStrategies = createAsyncThunk(
  'strategies/fetchStrategies',
  async (params?: any) => {
    const response = await apiService.getStrategies(params);
    return response.data.data;
  }
);

export const fetchStrategy = createAsyncThunk(
  'strategies/fetchStrategy',
  async (id: number) => {
    const response = await apiService.getStrategy(id);
    return response.data.data;
  }
);

export const createStrategy = createAsyncThunk(
  'strategies/createStrategy',
  async (strategyData: any) => {
    const response = await apiService.createStrategy(strategyData);
    return response.data.data;
  }
);

export const updateStrategy = createAsyncThunk(
  'strategies/updateStrategy',
  async ({ id, data }: { id: number; data: any }) => {
    const response = await apiService.updateStrategy(id, data);
    return response.data.data;
  }
);

export const deleteStrategy = createAsyncThunk(
  'strategies/deleteStrategy',
  async (id: number) => {
    await apiService.deleteStrategy(id);
    return id;
  }
);

const strategySlice = createSlice({
  name: 'strategies',
  initialState,
  reducers: {
    clearError: (state) => {
      state.error = null;
    },
    setCurrentStrategy: (state, action: PayloadAction<Strategy | null>) => {
      state.currentStrategy = action.payload;
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch strategies
      .addCase(fetchStrategies.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchStrategies.fulfilled, (state, action) => {
        state.loading = false;
        state.strategies = action.payload;
      })
      .addCase(fetchStrategies.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取策略列表失败';
      })
      // Fetch single strategy
      .addCase(fetchStrategy.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchStrategy.fulfilled, (state, action) => {
        state.loading = false;
        state.currentStrategy = action.payload;
      })
      .addCase(fetchStrategy.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取策略详情失败';
      })
      // Create strategy
      .addCase(createStrategy.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(createStrategy.fulfilled, (state, action) => {
        state.loading = false;
        state.strategies.unshift(action.payload);
      })
      .addCase(createStrategy.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '创建策略失败';
      })
      // Update strategy
      .addCase(updateStrategy.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(updateStrategy.fulfilled, (state, action) => {
        state.loading = false;
        const index = state.strategies.findIndex(s => s.id === action.payload.id);
        if (index !== -1) {
          state.strategies[index] = action.payload;
        }
        if (state.currentStrategy?.id === action.payload.id) {
          state.currentStrategy = action.payload;
        }
      })
      .addCase(updateStrategy.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '更新策略失败';
      })
      // Delete strategy
      .addCase(deleteStrategy.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(deleteStrategy.fulfilled, (state, action) => {
        state.loading = false;
        state.strategies = state.strategies.filter(s => s.id !== action.payload);
        if (state.currentStrategy?.id === action.payload) {
          state.currentStrategy = null;
        }
      })
      .addCase(deleteStrategy.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '删除策略失败';
      });
  },
});

export const { clearError, setCurrentStrategy } = strategySlice.actions;

// Selectors
export const selectStrategies = (state: RootState) => state.strategy.strategies;
export const selectCurrentStrategy = (state: RootState) => state.strategy.currentStrategy;
export const selectStrategiesLoading = (state: RootState) => state.strategy.loading;
export const selectStrategiesError = (state: RootState) => state.strategy.error;

export default strategySlice.reducer;