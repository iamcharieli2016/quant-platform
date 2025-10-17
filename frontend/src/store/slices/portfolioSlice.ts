import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { apiService } from '../../services/api';
import { RootState } from '../index';

interface Holding {
  symbol: string;
  name: string;
  quantity: number;
  avg_price: number;
  current_price: number;
  market_value: number;
  return: number;
  return_percent: number;
  weight: number;
}

interface Transaction {
  id: number;
  symbol: string;
  type: 'buy' | 'sell';
  quantity: number;
  price: number;
  amount: number;
  date: string;
}

interface Portfolio {
  id: number;
  name: string;
  description: string;
  type: 'real' | 'simulated' | 'backtest';
  status: 'active' | 'inactive' | 'closed';
  initial_capital: number;
  current_value: number;
  total_return: number;
  total_return_percent: number;
  created_at: string;
  updated_at: string;
  holdings: Holding[];
  performance_metrics?: {
    sharpe_ratio: number;
    max_drawdown: number;
    volatility: number;
    beta: number;
    alpha: number;
  };
  transactions?: Transaction[];
}

interface PortfolioState {
  portfolios: Portfolio[];
  currentPortfolio: Portfolio | null;
  loading: boolean;
  error: string | null;
}

const initialState: PortfolioState = {
  portfolios: [],
  currentPortfolio: null,
  loading: false,
  error: null,
};

// Async thunks
export const fetchPortfolios = createAsyncThunk(
  'portfolios/fetchPortfolios',
  async (params?: any) => {
    const response = await apiService.getPortfolios(params);
    return response.data.data;
  }
);

export const fetchPortfolio = createAsyncThunk(
  'portfolios/fetchPortfolio',
  async (id: number) => {
    const response = await apiService.getPortfolio(id);
    return response.data.data;
  }
);

export const createPortfolio = createAsyncThunk(
  'portfolios/createPortfolio',
  async (portfolioData: any) => {
    const response = await apiService.createPortfolio(portfolioData);
    return response.data.data;
  }
);

export const updatePortfolio = createAsyncThunk(
  'portfolios/updatePortfolio',
  async ({ id, data }: { id: number; data: any }) => {
    const response = await apiService.updatePortfolio(id, data);
    return response.data.data;
  }
);

export const deletePortfolio = createAsyncThunk(
  'portfolios/deletePortfolio',
  async (id: number) => {
    await apiService.deletePortfolio(id);
    return id;
  }
);

const portfolioSlice = createSlice({
  name: 'portfolios',
  initialState,
  reducers: {
    clearError: (state) => {
      state.error = null;
    },
    setCurrentPortfolio: (state, action: PayloadAction<Portfolio | null>) => {
      state.currentPortfolio = action.payload;
    },
    updatePortfolioValue: (state, action: PayloadAction<{ id: number; current_value: number; total_return_percent: number }>) => {
      const portfolio = state.portfolios.find(p => p.id === action.payload.id);
      if (portfolio) {
        portfolio.current_value = action.payload.current_value;
        portfolio.total_return_percent = action.payload.total_return_percent;
        portfolio.updated_at = new Date().toISOString();
      }
      if (state.currentPortfolio?.id === action.payload.id) {
        state.currentPortfolio.current_value = action.payload.current_value;
        state.currentPortfolio.total_return_percent = action.payload.total_return_percent;
        state.currentPortfolio.updated_at = new Date().toISOString();
      }
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch portfolios
      .addCase(fetchPortfolios.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchPortfolios.fulfilled, (state, action) => {
        state.loading = false;
        state.portfolios = action.payload;
      })
      .addCase(fetchPortfolios.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取投资组合列表失败';
      })
      // Fetch single portfolio
      .addCase(fetchPortfolio.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchPortfolio.fulfilled, (state, action) => {
        state.loading = false;
        state.currentPortfolio = action.payload;
      })
      .addCase(fetchPortfolio.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取投资组合详情失败';
      })
      // Create portfolio
      .addCase(createPortfolio.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(createPortfolio.fulfilled, (state, action) => {
        state.loading = false;
        state.portfolios.unshift(action.payload);
      })
      .addCase(createPortfolio.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '创建投资组合失败';
      })
      // Update portfolio
      .addCase(updatePortfolio.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(updatePortfolio.fulfilled, (state, action) => {
        state.loading = false;
        const index = state.portfolios.findIndex(p => p.id === action.payload.id);
        if (index !== -1) {
          state.portfolios[index] = action.payload;
        }
        if (state.currentPortfolio?.id === action.payload.id) {
          state.currentPortfolio = action.payload;
        }
      })
      .addCase(updatePortfolio.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '更新投资组合失败';
      })
      // Delete portfolio
      .addCase(deletePortfolio.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(deletePortfolio.fulfilled, (state, action) => {
        state.loading = false;
        state.portfolios = state.portfolios.filter(p => p.id !== action.payload);
        if (state.currentPortfolio?.id === action.payload) {
          state.currentPortfolio = null;
        }
      })
      .addCase(deletePortfolio.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '删除投资组合失败';
      });
  },
});

export const { clearError, setCurrentPortfolio, updatePortfolioValue } = portfolioSlice.actions;

// Selectors
export const selectPortfolios = (state: RootState) => state.portfolio.portfolios;
export const selectCurrentPortfolio = (state: RootState) => state.portfolio.currentPortfolio;
export const selectPortfoliosLoading = (state: RootState) => state.portfolio.loading;
export const selectPortfoliosError = (state: RootState) => state.portfolio.error;

export default portfolioSlice.reducer;