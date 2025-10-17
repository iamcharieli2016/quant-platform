import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { apiService } from '../../services/api';
import { RootState } from '../index';

interface StockData {
  symbol: string;
  name: string;
  price: number;
  change: number;
  change_percent: number;
  volume: number;
  market_cap: number;
  pe_ratio: number;
  pb_ratio: number;
  sector: string;
  industry: string;
}

interface KLineData {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

interface SectorData {
  name: string;
  stock_count: number;
  avg_change: number;
  top_stock: {
    name: string;
    change_percent: number;
  };
  total_market_cap: number;
}

interface MarketOverview {
  advancingStocks: number;
  decliningStocks: number;
  flatStocks: number;
  totalVolume: number;
}

interface MarketState {
  stockList: StockData[];
  klineData: KLineData[];
  sectorData: SectorData[];
  marketOverview: MarketOverview | null;
  loading: boolean;
  error: string | null;
}

const initialState: MarketState = {
  stockList: [],
  klineData: [],
  sectorData: [],
  marketOverview: null,
  loading: false,
  error: null,
};

// Async thunks
export const fetchStockList = createAsyncThunk(
  'market/fetchStockList',
  async (params?: any) => {
    const response = await apiService.getStockList(params);
    return response.data.data;
  }
);

export const fetchMarketData = createAsyncThunk(
  'market/fetchMarketData',
  async ({ symbol, period, start_date, end_date }: {
    symbol: string;
    period: string;
    start_date: string;
    end_date: string;
  }) => {
    const response = await apiService.getKLineData(symbol, period, start_date, end_date);
    return response.data.data;
  }
);

export const fetchSectorData = createAsyncThunk(
  'market/fetchSectorData',
  async () => {
    const response = await apiService.getSectorData();
    return response.data.data;
  }
);

export const fetchMarketOverview = createAsyncThunk(
  'market/fetchMarketOverview',
  async () => {
    const response = await apiService.getMarketOverview();
    return response.data.data;
  }
);

const marketSlice = createSlice({
  name: 'market',
  initialState,
  reducers: {
    clearError: (state) => {
      state.error = null;
    },
    updateStockPrice: (state, action: PayloadAction<{ symbol: string; price: number; change: number; change_percent: number }>) => {
      const stock = state.stockList.find(s => s.symbol === action.payload.symbol);
      if (stock) {
        stock.price = action.payload.price;
        stock.change = action.payload.change;
        stock.change_percent = action.payload.change_percent;
      }
    },
    setKlineData: (state, action: PayloadAction<KLineData[]>) => {
      state.klineData = action.payload;
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch stock list
      .addCase(fetchStockList.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchStockList.fulfilled, (state, action) => {
        state.loading = false;
        state.stockList = action.payload;
      })
      .addCase(fetchStockList.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取股票列表失败';
      })
      // Fetch market data (K-line)
      .addCase(fetchMarketData.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchMarketData.fulfilled, (state, action) => {
        state.loading = false;
        state.klineData = action.payload;
      })
      .addCase(fetchMarketData.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取K线数据失败';
      })
      // Fetch sector data
      .addCase(fetchSectorData.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchSectorData.fulfilled, (state, action) => {
        state.loading = false;
        state.sectorData = action.payload;
      })
      .addCase(fetchSectorData.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || '获取行业数据失败';
      })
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
      });
  },
});

export const { clearError, updateStockPrice, setKlineData } = marketSlice.actions;

// Selectors
export const selectStockList = (state: RootState) => state.market.stockList;
export const selectKlineData = (state: RootState) => state.market.klineData;
export const selectSectorData = (state: RootState) => state.market.sectorData;
export const selectMarketOverview = (state: RootState) => state.market.marketOverview;
export const selectMarketLoading = (state: RootState) => state.market.loading;
export const selectMarketError = (state: RootState) => state.market.error;

export default marketSlice.reducer;