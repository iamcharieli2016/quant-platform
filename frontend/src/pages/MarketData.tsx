import React, { useState, useEffect } from 'react';
import { Card, Table, Button, Space, Select, DatePicker, Input, Tag, Row, Col, Statistic, Tabs, Radio } from 'antd';
import { SearchOutlined, ReloadOutlined, AreaChartOutlined, BarChartOutlined } from '@ant-design/icons';
import { Line, Area, Candlestick } from '@ant-design/charts';
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import { fetchMarketData, fetchStockList, fetchSectorData } from '../store/slices/marketSlice';
import { formatCurrency, formatPercent, formatNumber } from '../utils/formatters';
import './MarketData.css';

const { RangePicker } = DatePicker;
const { Option } = Select;
const { TabPane } = Tabs;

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

const MarketData: React.FC = () => {
  const dispatch = useAppDispatch();
  const {
    stockList,
    loading,
    sectorData,
    marketOverview,
    klineData
  } = useAppSelector((state) => state.market);

  const [selectedSymbol, setSelectedSymbol] = useState<string>('000001');
  const [selectedPeriod, setSelectedPeriod] = useState<string>('1D');
  const [selectedDateRange, setSelectedDateRange] = useState<[string, string]>([
    new Date(Date.now() - 30 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
    new Date().toISOString().split('T')[0]
  ]);
  const [searchText, setSearchText] = useState<string>('');
  const [selectedSector, setSelectedSector] = useState<string>('');
  const [chartType, setChartType] = useState<'line' | 'candlestick'>('line');

  useEffect(() => {
    dispatch(fetchStockList());
    dispatch(fetchSectorData());
    dispatch(fetchMarketData({
      symbol: selectedSymbol,
      period: selectedPeriod,
      start_date: selectedDateRange[0],
      end_date: selectedDateRange[1]
    }));
  }, [dispatch, selectedSymbol, selectedPeriod, selectedDateRange]);

  const handleRefresh = () => {
    dispatch(fetchMarketData({
      symbol: selectedSymbol,
      period: selectedPeriod,
      start_date: selectedDateRange[0],
      end_date: selectedDateRange[1]
    }));
  };

  const handleSymbolChange = (symbol: string) => {
    setSelectedSymbol(symbol);
  };

  const handlePeriodChange = (period: string) => {
    setSelectedPeriod(period);
  };

  const handleDateRangeChange = (dates: any) => {
    if (dates) {
      setSelectedDateRange([
        dates[0].format('YYYY-MM-DD'),
        dates[1].format('YYYY-MM-DD')
      ]);
    }
  };

  const handleSearch = (value: string) => {
    setSearchText(value);
  };

  const handleSectorChange = (sector: string) => {
    setSelectedSector(sector);
  };

  const filteredStockList = stockList.filter(stock => {
    const matchesSearch = searchText === '' ||
      stock.symbol.toLowerCase().includes(searchText.toLowerCase()) ||
      stock.name.toLowerCase().includes(searchText.toLowerCase());

    const matchesSector = selectedSector === '' || stock.sector === selectedSector;

    return matchesSearch && matchesSector;
  });

  const stockColumns = [
    {
      title: '代码',
      dataIndex: 'symbol',
      key: 'symbol',
      width: 80,
      fixed: 'left' as const,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      width: 120,
      fixed: 'left' as const,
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
      dataIndex: 'change_percent',
      key: 'change_percent',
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
    {
      title: '市值',
      dataIndex: 'market_cap',
      key: 'market_cap',
      width: 120,
      render: (value: number) => formatCurrency(value / 1e8) + '亿',
    },
    {
      title: '市盈率',
      dataIndex: 'pe_ratio',
      key: 'pe_ratio',
      width: 100,
      render: (value: number) => value?.toFixed(2) || '-',
    },
    {
      title: '市净率',
      dataIndex: 'pb_ratio',
      key: 'pb_ratio',
      width: 100,
      render: (value: number) => value?.toFixed(2) || '-',
    },
    {
      title: '行业',
      dataIndex: 'sector',
      key: 'sector',
      width: 120,
      render: (sector: string) => <Tag color="blue">{sector}</Tag>,
    },
    {
      title: '操作',
      key: 'action',
      width: 80,
      fixed: 'right' as const,
      render: (_: any, record: StockData) => (
        <Button
          type="link"
          size="small"
          onClick={() => handleSymbolChange(record.symbol)}
        >
          查看
        </Button>
      ),
    },
  ];

  const sectorColumns = [
    {
      title: '行业',
      dataIndex: 'name',
      key: 'name',
      width: 150,
    },
    {
      title: '股票数量',
      dataIndex: 'stock_count',
      key: 'stock_count',
      width: 100,
      render: (value: number) => formatNumber(value),
    },
    {
      title: '平均涨幅',
      dataIndex: 'avg_change',
      key: 'avg_change',
      width: 120,
      render: (value: number) => (
        <span className={value >= 0 ? 'quant-positive' : 'quant-negative'}>
          {value >= 0 ? '+' : ''}{formatPercent(value)}
        </span>
      ),
    },
    {
      title: '领涨股票',
      dataIndex: 'top_stock',
      key: 'top_stock',
      width: 150,
      render: (stock: any) => stock ? `${stock.name} (${formatPercent(stock.change_percent)})` : '-',
    },
    {
      title: '总市值',
      dataIndex: 'total_market_cap',
      key: 'total_market_cap',
      width: 150,
      render: (value: number) => formatCurrency(value / 1e8) + '亿',
    },
  ];

  const klineConfig = {
    data: klineData,
    xField: 'date',
    yField: chartType === 'line' ? 'close' : undefined,
    ...(chartType === 'line' ? {
      smooth: true,
      color: '#1890ff',
    } : {
      openField: 'open',
      highField: 'high',
      lowField: 'low',
      closeField: 'close',
      color: ({ open, close }: any) => close >= open ? '#52c41a' : '#ff4d4f',
    }),
    height: 400,
    tooltip: {
      showCrosshairs: true,
      showMarkers: true,
    },
    interactions: [
      {
        type: 'tooltip',
      },
      {
        type: 'legend-active',
      },
    ],
  };

  const volumeConfig = {
    data: klineData,
    xField: 'date',
    yField: 'volume',
    height: 150,
    color: '#1890ff',
    tooltip: {
      showCrosshairs: false,
    },
  };

  const sectorPerformanceData = sectorData.map(sector => ({
    name: sector.name,
    value: sector.avg_change,
  }));

  const sectorChartConfig = {
    data: sectorPerformanceData,
    xField: 'name',
    yField: 'value',
    colorField: 'value',
    color: ({ value }: { value: number }) => {
      if (value >= 2) return '#52c41a';
      if (value >= 0) return '#faad14';
      return '#ff4d4f';
    },
    label: {
      position: 'top' as const,
      content: ({ value }: { value: number }) => `${value}%`,
    },
    height: 300,
  };

  return (
    <div className="market-data-container">
      <Row gutter={[16, 16]} className="market-overview">
        <Col xs={12} sm={6}>
          <Card size="small">
            <Statistic
              title="上涨家数"
              value={marketOverview?.advancingStocks || 2345}
              valueStyle={{ color: '#52c41a' }}
              prefix="↗"
            />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card size="small">
            <Statistic
              title="下跌家数"
              value={marketOverview?.decliningStocks || 1654}
              valueStyle={{ color: '#ff4d4f' }}
              prefix="↘"
            />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card size="small">
            <Statistic
              title="平盘家数"
              value={marketOverview?.flatStocks || 234}
              valueStyle={{ color: '#999' }}
            />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card size="small">
            <Statistic
              title="总成交额"
              value={marketOverview?.totalVolume || 876500000000}
              formatter={(value) => formatCurrency(Number(value) / 1e8) + '亿'}
            />
          </Card>
        </Col>
      </Row>

      <Tabs defaultActiveKey="1" className="market-tabs">
        <TabPane tab="股票列表" key="1">
          <Card
            title="股票行情"
            extra={
              <Space>
                <Input
                  placeholder="搜索股票代码或名称"
                  prefix={<SearchOutlined />}
                  onChange={(e) => handleSearch(e.target.value)}
                  style={{ width: 200 }}
                />
                <Select
                  placeholder="选择行业"
                  style={{ width: 120 }}
                  onChange={handleSectorChange}
                  allowClear
                >
                  <Option value="金融">金融</Option>
                  <Option value="科技">科技</Option>
                  <Option value="消费">消费</Option>
                  <Option value="医药">医药</Option>
                  <Option value="工业">工业</Option>
                </Select>
                <Button icon={<ReloadOutlined />} onClick={handleRefresh}>
                  刷新
                </Button>
              </Space>
            }
          >
            <Table
              columns={stockColumns}
              dataSource={filteredStockList}
              loading={loading}
              rowKey="symbol"
              pagination={{
                pageSize: 20,
                showSizeChanger: true,
                showTotal: (total) => `共 ${total} 只股票`,
              }}
              scroll={{ x: 1200, y: 400 }}
              size="small"
            />
          </Card>
        </TabPane>

        <TabPane tab="K线图" key="2">
          <Card
            title={`${selectedSymbol} - K线图`}
            extra={
              <Space>
                <Select
                  value={selectedSymbol}
                  onChange={handleSymbolChange}
                  style={{ width: 150 }}
                >
                  {stockList.slice(0, 10).map(stock => (
                    <Option key={stock.symbol} value={stock.symbol}>
                      {stock.name} ({stock.symbol})
                    </Option>
                  ))}
                </Select>
                <Radio.Group
                  value={chartType}
                  onChange={(e) => setChartType(e.target.value)}
                >
                  <Radio.Button value="line">线图</Radio.Button>
                  <Radio.Button value="candlestick">K线</Radio.Button>
                </Radio.Group>
                <Select
                  value={selectedPeriod}
                  onChange={handlePeriodChange}
                  style={{ width: 100 }}
                >
                  <Option value="1D">日线</Option>
                  <Option value="1W">周线</Option>
                  <Option value="1M">月线</Option>
                </Select>
                <RangePicker
                  value={[selectedDateRange[0], selectedDateRange[1]]}
                  onChange={handleDateRangeChange}
                  format="YYYY-MM-DD"
                />
                <Button icon={<ReloadOutlined />} onClick={handleRefresh}>
                  刷新
                </Button>
              </Space>
            }
          >
            <div className="chart-container">
              <div className="kline-chart">
                {chartType === 'line' ? (
                  <Area {...klineConfig} />
                ) : (
                  <Candlestick {...klineConfig} />
                )}
              </div>
              <div className="volume-chart">
                <Area {...volumeConfig} />
              </div>
            </div>
          </Card>
        </TabPane>

        <TabPane tab="行业分析" key="3">
          <Row gutter={[16, 16]}>
            <Col xs={24} lg={16}>
              <Card title="行业表现" extra={<BarChartOutlined />}>
                <Column {...sectorChartConfig} />
              </Card>
            </Col>
            <Col xs={24} lg={8}>
              <Card title="行业统计">
                <Table
                  columns={sectorColumns}
                  dataSource={sectorData}
                  pagination={false}
                  size="small"
                  scroll={{ y: 300 }}
                />
              </Card>
            </Col>
          </Row>
        </TabPane>
      </Tabs>
    </div>
  );
};

export default MarketData;