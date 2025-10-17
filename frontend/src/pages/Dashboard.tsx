import React, { useState, useEffect } from 'react';
import { Row, Col, Card, Statistic, Table, Tag, Progress, Button, Space, DatePicker } from 'antd';
import { ArrowUpOutlined, ArrowDownOutlined, SyncOutlined, AreaChartOutlined } from '@ant-design/icons';
import { Line, Area, Column } from '@ant-design/charts';
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import { fetchMarketOverview, fetchPortfolioSummary, fetchBacktestSummary } from '../store/slices/dashboardSlice';
import { formatCurrency, formatPercent, formatNumber } from '../utils/formatters';
import './Dashboard.css';

const { RangePicker } = DatePicker;

interface MarketData {
  symbol: string;
  name: string;
  price: number;
  change: number;
  changePercent: number;
  volume: number;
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

const Dashboard: React.FC = () => {
  const dispatch = useAppDispatch();
  const { marketOverview, portfolioSummary, backtestSummary, loading } = useAppSelector(
    (state) => state.dashboard
  );

  const [selectedDateRange, setSelectedDateRange] = useState<[string, string]>([
    new Date(Date.now() - 30 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
    new Date().toISOString().split('T')[0]
  ]);

  useEffect(() => {
    loadDashboardData();
  }, [selectedDateRange]);

  const loadDashboardData = async () => {
    try {
      await Promise.all([
        dispatch(fetchMarketOverview()),
        dispatch(fetchPortfolioSummary()),
        dispatch(fetchBacktestSummary())
      ]);
    } catch (error) {
      console.error('Failed to load dashboard data:', error);
    }
  };

  const handleRefresh = () => {
    loadDashboardData();
  };

  const handleDateRangeChange = (dates: any) => {
    if (dates) {
      setSelectedDateRange([
        dates[0].format('YYYY-MM-DD'),
        dates[1].format('YYYY-MM-DD')
      ]);
    }
  };

  // Mock data for charts
  const performanceData = [
    { date: '2024-01-01', value: 100000, benchmark: 100000 },
    { date: '2024-01-02', value: 101000, benchmark: 100500 },
    { date: '2024-01-03', value: 102500, benchmark: 101000 },
    { date: '2024-01-04', value: 101800, benchmark: 100800 },
    { date: '2024-01-05', value: 103200, benchmark: 101200 },
    { date: '2024-01-06', value: 104000, benchmark: 101500 },
    { date: '2024-01-07', value: 103500, benchmark: 101300 },
  ];

  const allocationData = [
    { type: '股票', value: 65 },
    { type: '债券', value: 20 },
    { type: '现金', value: 10 },
    { type: '其他', value: 5 },
  ];

  const sectorData = [
    { sector: '科技', allocation: 25, return: 12.5 },
    { sector: '金融', allocation: 20, return: 8.3 },
    { sector: '消费', allocation: 15, return: 6.7 },
    { sector: '医药', allocation: 12, return: 9.2 },
    { sector: '工业', allocation: 10, return: 5.1 },
    { sector: '其他', allocation: 18, return: 7.8 },
  ];

  const marketColumns = [
    {
      title: '代码',
      dataIndex: 'symbol',
      key: 'symbol',
      width: 80,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      width: 120,
    },
    {
      title: '现价',
      dataIndex: 'price',
      key: 'price',
      width: 100,
      render: (price: number) => formatCurrency(price),
    },
    {
      title: '涨跌',
      dataIndex: 'change',
      key: 'change',
      width: 100,
      render: (change: number) => (
        <span className={change >= 0 ? 'quant-positive' : 'quant-negative'}>
          {change >= 0 ? '+' : ''}{formatCurrency(change)}
        </span>
      ),
    },
    {
      title: '涨跌幅',
      dataIndex: 'changePercent',
      key: 'changePercent',
      width: 100,
      render: (percent: number) => (
        <span className={percent >= 0 ? 'quant-positive' : 'quant-negative'}>
          {percent >= 0 ? '+' : ''}{formatPercent(percent)}
        </span>
      ),
    },
    {
      title: '成交量',
      dataIndex: 'volume',
      key: 'volume',
      width: 120,
      render: (volume: number) => formatNumber(volume),
    },
  ];

  const marketData: MarketData[] = [
    { symbol: '000001', name: '平安银行', price: 12.45, change: 0.23, changePercent: 1.88, volume: 12345678 },
    { symbol: '000002', name: '万科A', price: 15.67, change: -0.34, changePercent: -2.12, volume: 9876543 },
    { symbol: '600519', name: '贵州茅台', price: 1678.90, change: 12.45, changePercent: 0.75, volume: 2345678 },
    { symbol: '000858', name: '五粮液', price: 145.67, change: -2.34, changePercent: -1.58, volume: 3456789 },
  ];

  const performanceConfig = {
    data: performanceData,
    xField: 'date',
    yField: 'value',
    seriesField: 'type',
    smooth: true,
    height: 300,
    legend: {
      position: 'top-right' as const,
    },
    color: ['#1890ff', '#52c41a'],
  };

  const allocationConfig = {
    data: allocationData,
    angleField: 'value',
    colorField: 'type',
    radius: 0.8,
    label: {
      type: 'outer',
      content: '{name} {percentage}',
    },
    interactions: [
      {
        type: 'element-active',
      },
    ],
    height: 300,
  };

  const sectorConfig = {
    data: sectorData,
    xField: 'sector',
    yField: 'return',
    colorField: 'return',
    color: ({ return: value }: { return: number }) => {
      if (value >= 10) return '#52c41a';
      if (value >= 5) return '#faad14';
      return '#ff4d4f';
    },
    label: {
      position: 'top' as const,
      content: ({ return: value }: { return: number }) => `${value}%`,
    },
    height: 300,
  };

  return (
    <div className="dashboard-container">
      <div className="dashboard-header">
        <div className="dashboard-title">
          <h2>仪表盘</h2>
          <p>量化交易概览与实时监控</p>
        </div>
        <div className="dashboard-controls">
          <Space>
            <RangePicker
              value={[selectedDateRange[0], selectedDateRange[1]]}
              onChange={handleDateRangeChange}
              format="YYYY-MM-DD"
            />
            <Button
              type="primary"
              icon={<SyncOutlined />}
              onClick={handleRefresh}
              loading={loading}
            >
              刷新
            </Button>
          </Space>
        </div>
      </div>

      <Row gutter={[16, 16]} className="dashboard-metrics">
        <Col xs={24} sm={12} md={6}>
          <Card className="quant-metric-card">
            <Statistic
              title="总资产"
              value={portfolioSummary?.totalValue || 1250000}
              precision={2}
              valueStyle={{ color: '#1890ff' }}
              prefix="¥"
              formatter={formatCurrency}
            />
          </Card>
        </Col>

        <Col xs={24} sm={12} md={6}>
          <Card className="quant-metric-card">
            <Statistic
              title="总收益"
              value={portfolioSummary?.totalReturnPercent || 15.6}
              precision={2}
              valueStyle={{ color: portfolioSummary?.totalReturnPercent >= 0 ? '#52c41a' : '#ff4d4f' }}
              prefix={portfolioSummary?.totalReturnPercent >= 0 ? '+' : ''}
              suffix="%"
            />
          </Card>
        </Col>

        <Col xs={24} sm={12} md={6}>
          <Card className="quant-metric-card">
            <Statistic
              title="今日收益"
              value={portfolioSummary?.todayReturnPercent || 2.3}
              precision={2}
              valueStyle={{ color: portfolioSummary?.todayReturnPercent >= 0 ? '#52c41a' : '#ff4d4f' }}
              prefix={portfolioSummary?.todayReturnPercent >= 0 ? '+' : ''}
              suffix="%"
            />
          </Card>
        </Col>

        <Col xs={24} sm={12} md={6}>
          <Card className="quant-metric-card">
            <Statistic
              title="活跃回测"
              value={backtestSummary?.activeBacktests || 3}
              precision={0}
              valueStyle={{ color: '#1890ff' }}
              suffix="个"
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} className="dashboard-charts">
        <Col xs={24} lg={16}>
          <Card
            title="投资组合表现"
            extra={<AreaChartOutlined />}
            className="quant-chart-container"
          >
            <Line {...performanceConfig} />
          </Card>
        </Col>

        <Col xs={24} lg={8}>
          <Card
            title="资产配置"
            className="quant-chart-container"
          >
            <Area {...allocationConfig} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} className="dashboard-tables">
        <Col xs={24} lg={12}>
          <Card
            title="市场行情"
            extra={
              <Space>
                <Tag color="green">上涨 {marketOverview?.advancingStocks || 2500}</Tag>
                <Tag color="red">下跌 {marketOverview?.decliningStocks || 1500}</Tag>
              </Space>
            }
            className="quant-chart-container"
          >
            <Table
              columns={marketColumns}
              dataSource={marketData}
              pagination={false}
              size="small"
              scroll={{ y: 300 }}
            />
          </Card>
        </Col>

        <Col xs={24} lg={12}>
          <Card
            title="行业表现"
            className="quant-chart-container"
          >
            <Column {...sectorConfig} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} className="dashboard-backtests">
        <Col xs={24}>
          <Card
            title="最近回测"
            extra={
              <Button type="link">查看全部</Button>
            }
            className="quant-chart-container"
          >
            <div className="backtest-summary">
              <Row gutter={[16, 16]}>
                <Col xs={12} sm={6}>
                  <div className="backtest-metric">
                    <div className="metric-value">{backtestSummary?.totalBacktests || 12}</div>
                    <div className="metric-label">总回测数</div>
                  </div>
                </Col>
                <Col xs={12} sm={6}>
                  <div className="backtest-metric">
                    <div className="metric-value">{backtestSummary?.completedBacktests || 8}</div>
                    <div className="metric-label">已完成</div>
                  </div>
                </Col>
                <Col xs={12} sm={6}>
                  <div className="backtest-metric">
                    <div className="metric-value">{formatPercent(backtestSummary?.averageReturn || 8.5)}</div>
                    <div className="metric-label">平均收益</div>
                  </div>
                </Col>
                <Col xs={12} sm={6}>
                  <div className="backtest-metric">
                    <div className="metric-value">{backtestSummary?.activeBacktests || 3}</div>
                    <div className="metric-label">进行中</div>
                  </div>
                </Col>
              </Row>
            </div>
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default Dashboard;