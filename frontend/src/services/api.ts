import axios, { AxiosInstance, AxiosRequestConfig, AxiosResponse } from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000/api/v1';

interface ApiResponse<T = any> {
  success: boolean;
  data: T;
  message?: string;
  error?: string;
}

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.setupInterceptors();
  }

  private setupInterceptors() {
    // Request interceptor
    this.client.interceptors.request.use(
      (config) => {
        const token = localStorage.getItem('access_token');
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => {
        return Promise.reject(error);
      }
    );

    // Response interceptor
    this.client.interceptors.response.use(
      (response: AxiosResponse<ApiResponse>) => {
        return response;
      },
      async (error) => {
        const originalRequest = error.config;

        if (error.response?.status === 401 && !originalRequest._retry) {
          originalRequest._retry = true;

          try {
            const refreshToken = localStorage.getItem('refresh_token');
            if (refreshToken) {
              const response = await this.refreshToken(refreshToken);
              const { access_token } = response.data;

              localStorage.setItem('access_token', access_token);
              originalRequest.headers.Authorization = `Bearer ${access_token}`;

              return this.client(originalRequest);
            }
          } catch (refreshError) {
            localStorage.removeItem('access_token');
            localStorage.removeItem('refresh_token');
            window.location.href = '/login';
            return Promise.reject(refreshError);
          }
        }

        return Promise.reject(error);
      }
    );
  }

  // Auth endpoints
  async login(username: string, password: string): Promise<AxiosResponse<ApiResponse<{ access_token: string; refresh_token: string; user: any }>>> {
    return this.client.post('/auth/login', { username, password });
  }

  async refreshToken(refresh_token: string): Promise<AxiosResponse<ApiResponse<{ access_token: string }>>> {
    return this.client.post('/auth/refresh', { refresh_token });
  }

  async getCurrentUser(): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get('/auth/me');
  }

  // Market data endpoints
  async getStockList(params?: any): Promise<AxiosResponse<ApiResponse<StockData[]>>> {
    return this.client.get('/market/stocks', { params });
  }

  async getMarketOverview(): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get('/market/overview');
  }

  async getKLineData(symbol: string, period: string, start_date: string, end_date: string): Promise<AxiosResponse<ApiResponse<KLineData[]>>> {
    return this.client.get(`/market/kline/${symbol}`, {
      params: { period, start_date, end_date }
    });
  }

  async getSectorData(): Promise<AxiosResponse<ApiResponse<any[]>>> {
    return this.client.get('/market/sectors');
  }

  // Strategy endpoints
  async getStrategies(params?: any): Promise<AxiosResponse<ApiResponse<any[]>>> {
    return this.client.get('/strategies', { params });
  }

  async getStrategy(id: number): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get(`/strategies/${id}`);
  }

  async createStrategy(data: any): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.post('/strategies', data);
  }

  async updateStrategy(id: number, data: any): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.put(`/strategies/${id}`, data);
  }

  async deleteStrategy(id: number): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.delete(`/strategies/${id}`);
  }

  // Backtest endpoints
  async getBacktests(params?: any): Promise<AxiosResponse<ApiResponse<any[]>>> {
    return this.client.get('/backtests', { params });
  }

  async getBacktest(id: number): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get(`/backtests/${id}`);
  }

  async createBacktest(data: any): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.post('/backtests', data);
  }

  async deleteBacktest(id: number): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.delete(`/backtests/${id}`);
  }

  async stopBacktest(id: number): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.post(`/backtests/${id}/stop`);
  }

  // Portfolio endpoints
  async getPortfolios(params?: any): Promise<AxiosResponse<ApiResponse<any[]>>> {
    return this.client.get('/portfolios', { params });
  }

  async getPortfolio(id: number): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get(`/portfolios/${id}`);
  }

  async createPortfolio(data: any): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.post('/portfolios', data);
  }

  async updatePortfolio(id: number, data: any): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.put(`/portfolios/${id}`, data);
  }

  async deletePortfolio(id: number): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.delete(`/portfolios/${id}`);
  }

  // Dashboard endpoints
  async getDashboardOverview(): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get('/dashboard/overview');
  }

  async getPortfolioSummary(): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get('/dashboard/portfolio-summary');
  }

  async getBacktestSummary(): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get('/dashboard/backtest-summary');
  }

  async getMarketOverview(): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get('/dashboard/market-overview');
  }

  // Data collection endpoints
  async syncMarketData(): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.post('/data/sync-market-data');
  }

  async getDataSyncStatus(): Promise<AxiosResponse<ApiResponse<any>>> {
    return this.client.get('/data/sync-status');
  }

  // Generic request method
  async request<T = any>(config: AxiosRequestConfig): Promise<AxiosResponse<ApiResponse<T>>> {
    return this.client.request(config);
  }

  // Upload file method
  async uploadFile(endpoint: string, file: File, additionalData?: any): Promise<AxiosResponse<ApiResponse<any>>> {
    const formData = new FormData();
    formData.append('file', file);

    if (additionalData) {
      Object.keys(additionalData).forEach(key => {
        formData.append(key, additionalData[key]);
      });
    }

    return this.client.post(endpoint, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
  }
}

export const apiService = new ApiService();
export default apiService;