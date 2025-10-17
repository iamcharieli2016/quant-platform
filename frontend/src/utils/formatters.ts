export const formatCurrency = (value: number, currency: string = 'CNY'): string => {
  if (value === null || value === undefined) return '-';

  const formatter = new Intl.NumberFormat('zh-CN', {
    style: 'currency',
    currency: currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  return formatter.format(value);
};

export const formatPercent = (value: number, decimals: number = 2): string => {
  if (value === null || value === undefined) return '-';

  return `${value >= 0 ? '+' : ''}${value.toFixed(decimals)}%`;
};

export const formatNumber = (value: number, decimals: number = 0): string => {
  if (value === null || value === undefined) return '-';

  if (value >= 1e8) {
    return `${(value / 1e8).toFixed(decimals)}亿`;
  } else if (value >= 1e4) {
    return `${(value / 1e4).toFixed(decimals)}万`;
  }

  return value.toLocaleString('zh-CN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
};

export const formatDate = (date: string | Date, format: string = 'YYYY-MM-DD'): string => {
  const dateObj = typeof date === 'string' ? new Date(date) : date;

  if (isNaN(dateObj.getTime())) return '-';

  const year = dateObj.getFullYear();
  const month = String(dateObj.getMonth() + 1).padStart(2, '0');
  const day = String(dateObj.getDate()).padStart(2, '0');
  const hours = String(dateObj.getHours()).padStart(2, '0');
  const minutes = String(dateObj.getMinutes()).padStart(2, '0');
  const seconds = String(dateObj.getSeconds()).padStart(2, '0');

  switch (format) {
    case 'YYYY-MM-DD':
      return `${year}-${month}-${day}`;
    case 'YYYY-MM-DD HH:mm':
      return `${year}-${month}-${day} ${hours}:${minutes}`;
    case 'YYYY-MM-DD HH:mm:ss':
      return `${year}-${month}-${day} ${hours}:${minutes}:${seconds}`;
    case 'MM-DD':
      return `${month}-${day}`;
    default:
      return `${year}-${month}-${day}`;
  }
};

export const formatTime = (seconds: number): string => {
  if (seconds < 60) {
    return `${seconds}秒`;
  } else if (seconds < 3600) {
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;
    return `${minutes}分${remainingSeconds}秒`;
  } else {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const remainingSeconds = seconds % 60;
    return `${hours}时${minutes}分${remainingSeconds}秒`;
  }
};

export const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 B';

  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));

  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};

export const formatDuration = (startDate: string | Date, endDate: string | Date): string => {
  const start = new Date(startDate);
  const end = new Date(endDate);
  const diffMs = end.getTime() - start.getTime();

  const days = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  const hours = Math.floor((diffMs % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60));
  const minutes = Math.floor((diffMs % (1000 * 60 * 60)) / (1000 * 60));

  if (days > 0) {
    return `${days}天${hours}小时${minutes}分钟`;
  } else if (hours > 0) {
    return `${hours}小时${minutes}分钟`;
  } else {
    return `${minutes}分钟`;
  }
};

export const formatChange = (value: number, isPercent: boolean = false): { text: string; color: string } => {
  if (value > 0) {
    return {
      text: isPercent ? `+${value.toFixed(2)}%` : `+${formatCurrency(value)}`,
      color: '#52c41a'
    };
  } else if (value < 0) {
    return {
      text: isPercent ? `${value.toFixed(2)}%` : formatCurrency(value),
      color: '#ff4d4f'
    };
  } else {
    return {
      text: isPercent ? '0.00%' : formatCurrency(0),
      color: '#666'
    };
  }
};

export const formatSharpeRatio = (value: number): string => {
  if (value === null || value === undefined) return '-';

  return value.toFixed(2);
};

export const formatMaxDrawdown = (value: number): string => {
  if (value === null || value === undefined) return '-';

  return `${Math.abs(value).toFixed(2)}%`;
};

export const formatWinRate = (value: number): string => {
  if (value === null || value === undefined) return '-';

  return `${(value * 100).toFixed(1)}%`;
};

export const formatTradeCount = (value: number): string => {
  if (value === null || value === undefined) return '-';

  return value.toLocaleString();
};

// 计算相关工具函数
export const calculateReturn = (currentValue: number, initialValue: number): number => {
  if (initialValue === 0) return 0;
  return ((currentValue - initialValue) / initialValue) * 100;
};

export const calculateAnnualizedReturn = (totalReturn: number, days: number): number => {
  if (days === 0) return 0;
  const years = days / 365;
  return Math.pow(1 + totalReturn / 100, 1 / years) - 1;
};

export const calculateVolatility = (returns: number[]): number => {
  if (returns.length === 0) return 0;

  const avg = returns.reduce((sum, r) => sum + r, 0) / returns.length;
  const variance = returns.reduce((sum, r) => sum + Math.pow(r - avg, 2), 0) / returns.length;
  return Math.sqrt(variance) * Math.sqrt(252); // 年化波动率
};

export const calculateSharpeRatio = (returns: number[], riskFreeRate: number = 0.03): number => {
  const avgReturn = returns.reduce((sum, r) => sum + r, 0) / returns.length;
  const volatility = calculateVolatility(returns);

  if (volatility === 0) return 0;

  return (avgReturn * 252 - riskFreeRate) / volatility;
};

export const calculateMaxDrawdown = (values: number[]): number => {
  if (values.length === 0) return 0;

  let maxDrawdown = 0;
  let peak = values[0];

  for (let i = 1; i < values.length; i++) {
    if (values[i] > peak) {
      peak = values[i];
    }

    const drawdown = (peak - values[i]) / peak;
    if (drawdown > maxDrawdown) {
      maxDrawdown = drawdown;
    }
  }

  return maxDrawdown * 100;
};