import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { apiService } from '../../services/api';
import { RootState } from '../index';

interface MarketOverview {
  advancingStocks: number;
  decliningStocks: number;
  flatStocks: number;
  totalVolume: number;
}

interface PortfolioSummary {
  totalValue: number;
  totalReturn: number;
  totalReturnPercent: number;
  todayReturn: number;
  todayReturnPercent: number;
}

interface BacktestSummary {
  totalBacktests: number;
  activeBacktests: number;
  completedBacktests: number;
  averageReturn: number;
}

interface DashboardState {
  marketOverview: MarketOverview | null;
  portfolioSummary: PortfolioSummary | null;
  backtestSummary: BacktestSummary | null;
  loading: boolean;
  error: string | null;
}

const initialState: DashboardState = {
  marketOverview: null,
  portfolioSummary: null,
  backtestSummary: null,
  loading: false,
  error: null,
};

// Async thunks
export const fetchMarketOverview = createAsyncThunk(
  'dashboard/fetchMarketOverview',
  async () => {
    const response = await apiService.getMarketOverview();
    return response.data.data;
  }
);

export const fetchPortfolioSummary = createAsyncThunk(
  'dashboard/fetchPortfolioSummary',
  async () => {
    const response = await apiService.getPortfolioSummary();
    return response.data.data;
  }
);

export const fetchBacktestSummary = createAsyncThunk(
  'dashboard/fetchBacktestSummary',
  async () => {
    const response = await apiService.getBacktestSummary();
    return response.data.data;
  }
);

export const fetchDashboardOverview = createAsyncThunk(
  'dashboard/fetchDashboardOverview',
  async () => {
    const response = await apiService.getDashboardOverview();
    return response.data.data;
  }
);

const dashboardSlice = createSlice({
  name: 'dashboard',
  initialState,
  reducers: {
    clearError: (state) => {
      state.error = null;
    },
    updateMarketOverview: (state, action: PayloadAction<MarketOverview>) => {
      state.marketOverview = action.payload;
    },
    updatePortfolioSummary: (state, action: PayloadAction<PortfolioSummary>) => {
      state.portfolioSummary = action.payload;
    },
    updateBacktestSummary: (state, action: PayloadAction<BacktestSummary>) => {
      state.backtestSummary = action.payload;
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch market overview
      .addCase(fetchMarketOverview.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchMarketOverview.fulfilled, (state, action) => {
        state.loading = false;
        state.marketOverview = action.payload;
      })
      .addCase(fetchMarketOverview.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取市场概览失败';
      })
      // Fetch portfolio summary
      .addCase(fetchPortfolioSummary.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchPortfolioSummary.fulfilled, (state, action) => {
        state.loading = false;
        state.portfolioSummary = action.payload;
      })
      .addCase(fetchPortfolioSummary.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取投资组合概览失败';
      })
      // Fetch backtest summary
      .addCase(fetchBacktestSummary.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchBacktestSummary.fulfilled, (state, action) => {
        state.loading = false;
        state.backtestSummary = action.payload;
      })
      .addCase(fetchBacktestSummary.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取回测概览失败';
      })
      // Fetch dashboard overview
      .addCase(fetchDashboardOverview.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchDashboardOverview.fulfilled, (state, action) => {
        state.loading = false;
        const { marketOverview, portfolioSummary, backtestSummary } = action.payload;
        state.marketOverview = marketOverview;
        state.portfolioSummary = portfolioSummary;
        state.backtestSummary = backtestSummary;
      })
      .addCase(fetchDashboardOverview.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取仪表板概览失败';
      });
  },
});

export const { clearError, updateMarketOverview, updatePortfolioSummary, updateBacktestSummary } = dashboardSlice.actions;

// Selectors
export const selectMarketOverview = (state: RootState) => state.dashboard.marketOverview;
export const selectPortfolioSummary = (state: RootState) => state.dashboard.portfolioSummary;
export const selectBacktestSummary = (state: RootState) => state.dashboard.backtestSummary;
export const selectDashboardLoading = (state: RootState) => state.dashboard.loading;
export const selectDashboardError = (state: RootState) => state.dashboard.error;

export default dashboardSlice.reducer;