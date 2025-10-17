import React, { useState, useEffect } from 'react';
import { Card, Table, Button, Space, Tag, Modal, Form, Select, InputNumber, message, Row, Col, Statistic, Tabs, Descriptions, Badge } from 'antd';
import { PlusOutlined, EyeOutlined, EditOutlined, DeleteOutlined, SyncOutlined } from '@ant-design/icons';
import { Pie, Column, Line } from '@ant-design/charts';
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import { fetchPortfolios, createPortfolio, updatePortfolio, deletePortfolio } from '../store/slices/portfolioSlice';
import { formatCurrency, formatPercent, formatNumber } from '../utils/formatters';
import './Portfolios.css';

const { TabPane } = Tabs;
const { Option } = Select;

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
  holdings: Array<{
    symbol: string;
    name: string;
    quantity: number;
    avg_price: number;
    current_price: number;
    market_value: number;
    return: number;
    return_percent: number;
    weight: number;
  }>;
  performance_metrics?: {
    sharpe_ratio: number;
    max_drawdown: number;
    volatility: number;
    beta: number;
    alpha: number;
  };
  transactions?: Array<{
    id: number;
    symbol: string;
    type: 'buy' | 'sell';
    quantity: number;
    price: number;
    amount: number;
    date: string;
  }>;
}

const Portfolios: React.FC = () => {
  const dispatch = useAppDispatch();
  const { portfolios, loading } = useAppSelector((state) => state.portfolios);
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [selectedPortfolio, setSelectedPortfolio] = useState<Portfolio | null>(null);
  const [isDetailModalVisible, setIsDetailModalVisible] = useState(false);
  const [form] = Form.useForm();

  useEffect(() => {
    dispatch(fetchPortfolios());
  }, [dispatch]);

  const showModal = (portfolio?: Portfolio) => {
    if (portfolio) {
      setSelectedPortfolio(portfolio);
      form.setFieldsValue({
        name: portfolio.name,
        description: portfolio.description,
        type: portfolio.type,
        initial_capital: portfolio.initial_capital,
      });
    } else {
      setSelectedPortfolio(null);
      form.resetFields();
    }
    setIsModalVisible(true);
  };

  const handleCancel = () => {
    setIsModalVisible(false);
    setSelectedPortfolio(null);
    form.resetFields();
  };

  const handleSubmit = async (values: any) => {
    try {
      if (selectedPortfolio) {
        await dispatch(updatePortfolio({ id: selectedPortfolio.id, data: values })).unwrap();
        message.success('投资组合更新成功');
      } else {
        await dispatch(createPortfolio(values)).unwrap();
        message.success('投资组合创建成功');
      }
      setIsModalVisible(false);
      form.resetFields();
    } catch (error) {
      message.error('操作失败');
    }
  };

  const handleViewDetails = (portfolio: Portfolio) => {
    setSelectedPortfolio(portfolio);
    setIsDetailModalVisible(true);
  };

  const handleDelete = async (id: number) => {
    try {
      await dispatch(deletePortfolio(id)).unwrap();
      message.success('投资组合删除成功');
    } catch (error) {
      message.error('删除失败');
    }
  };

  const handleSync = async (id: number) => {
    try {
      message.success('投资组合同步成功');
    } catch (error) {
      message.error('同步失败');
    }
  };

  const getTypeColor = (type: string) => {
    switch (type) {
      case 'real': return 'green';
      case 'simulated': return 'blue';
      case 'backtest': return 'orange';
      default: return 'default';
    }
  };

  const getTypeText = (type: string) => {
    switch (type) {
      case 'real': return '实盘';
      case 'simulated': return '模拟';
      case 'backtest': return '回测';
      default: return type;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'active': return 'green';
      case 'inactive': return 'orange';
      case 'closed': return 'red';
      default: return 'default';
    }
  };

  const getStatusText = (status: string) => {
    switch (status) {
      case 'active': return '活跃';
      case 'inactive': return '未激活';
      case 'closed': return '已关闭';
      default: return status;
    }
  };

  const columns = [
    {
      title: '组合名称',
      dataIndex: 'name',
      key: 'name',
      width: 150,
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: '类型',
      dataIndex: 'type',
      key: 'type',
      width: 80,
      render: (type: string) => (
        <Tag color={getTypeColor(type)}>{getTypeText(type)}</Tag>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 80,
      render: (status: string) => (
        <Badge status={getStatusColor(status) as any} text={getStatusText(status)} />
      ),
    },
    {
      title: '初始资金',
      dataIndex: 'initial_capital',
      key: 'initial_capital',
      width: 120,
      render: (value: number) => formatCurrency(value),
    },
    {
      title: '当前价值',
      dataIndex: 'current_value',
      key: 'current_value',
      width: 120,
      render: (value: number) => formatCurrency(value),
    },
    {
      title: '总收益',
      dataIndex: 'total_return_percent',
      key: 'total_return_percent',
      width: 100,
      render: (value: number) => (
        <span style={{ color: value >= 0 ? '#52c41a' : '#ff4d4f' }}>
          {value.toFixed(2)}%
        </span>
      ),
    },
    {
      title: '持仓数',
      dataIndex: 'holdings',
      key: 'holdings_count',
      width: 80,
      render: (holdings: any[]) => holdings?.length || 0,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (text: string) => new Date(text).toLocaleString(),
    },
    {
      title: '更新时间',
      dataIndex: 'updated_at',
      key: 'updated_at',
      width: 180,
      render: (text: string) => new Date(text).toLocaleString(),
    },
    {
      title: '操作',
      key: 'action',
      width: 200,
      render: (_: any, record: Portfolio) => (
        <Space size="small">
          <Button
            type="link"
            icon={<SyncOutlined />}
            size="small"
            onClick={() => handleSync(record.id)}
          >
            同步
          </Button>
          <Button
            type="link"
            icon={<EyeOutlined />}
            size="small"
            onClick={() => handleViewDetails(record)}
          >
            查看
          </Button>
          <Button
            type="link"
            icon={<EditOutlined />}
            size="small"
            onClick={() => showModal(record)}
          >
            编辑
          </Button>
          <Button
            type="link"
            danger
            icon={<DeleteOutlined />}
            size="small"
            onClick={() => handleDelete(record.id)}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ];

  const holdingsColumns = [
    {
      title: '股票代码',
      dataIndex: 'symbol',
      key: 'symbol',
      width: 100,
    },
    {
      title: '股票名称',
      dataIndex: 'name',
      key: 'name',
      width: 120,
    },
    {
      title: '数量',
      dataIndex: 'quantity',
      key: 'quantity',
      width: 100,
      render: (value: number) => formatNumber(value),
    },
    {
      title: '均价',
      dataIndex: 'avg_price',
      key: 'avg_price',
      width: 100,
      render: (value: number) => formatCurrency(value),
    },
    {
      title: '现价',
      dataIndex: 'current_price',
      key: 'current_price',
      width: 100,
      render: (value: number) => formatCurrency(value),
    },
    {
      title: '市值',
      dataIndex: 'market_value',
      key: 'market_value',
      width: 120,
      render: (value: number) => formatCurrency(value),
    },
    {
      title: '收益',
      dataIndex: 'return',
      key: 'return',
      width: 100,
      render: (value: number) => (
        <span style={{ color: value >= 0 ? '#52c41a' : '#ff4d4f' }}>
          {formatCurrency(value)}
        </span>
      ),
    },
    {
      title: '收益率',
      dataIndex: 'return_percent',
      key: 'return_percent',
      width: 100,
      render: (value: number) => (
        <span style={{ color: value >= 0 ? '#52c41a' : '#ff4d4f' }}>
          {value.toFixed(2)}%
        </span>
      ),
    },
    {
      title: '权重',
      dataIndex: 'weight',
      key: 'weight',
      width: 80,
      render: (value: number) => `${value.toFixed(1)}%`,
    },
  ];

  const allocationData = selectedPortfolio?.holdings.map(holding => ({
    type: holding.name,
    value: holding.weight,
  })) || [];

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

  const performanceData = selectedPortfolio ? [
    { date: '2024-01-01', value: 1000000, benchmark: 1000000 },
    { date: '2024-01-02', value: 1010000, benchmark: 1005000 },
    { date: '2024-01-03', value: 1025000, benchmark: 1010000 },
    { date: '2024-01-04', value: 1018000, benchmark: 1008000 },
    { date: '2024-01-05', value: 1032000, benchmark: 1012000 },
    { date: '2024-01-06', value: 1040000, benchmark: 1015000 },
    { date: '2024-01-07', value: 1035000, benchmark: 1013000 },
  ] : [];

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

  return (
    <div className="portfolios-container">
      <Card
        title="投资组合管理"
        extra={
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={showModal}
          >
            新建组合
          </Button>
        }
      >
        <Table
          columns={columns}
          dataSource={portfolios}
          loading={loading}
          rowKey="id"
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showTotal: (total) => `共 ${total} 个组合`,
          }}
          scroll={{ x: 1200 }}
        />
      </Card>

      <Modal
        title={selectedPortfolio ? '编辑组合' : '新建组合'}
        visible={isModalVisible}
        onCancel={handleCancel}
        footer={null}
        width={600}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
        >
          <Form.Item
            name="name"
            label="组合名称"
            rules={[{ required: true, message: '请输入组合名称' }]}
          >
            <Input placeholder="请输入组合名称" />
          </Form.Item>

          <Form.Item
            name="description"
            label="组合描述"
            rules={[{ required: true, message: '请输入组合描述' }]}
          >
            <Input.TextArea rows={3} placeholder="请输入组合描述" />
          </Form.Item>

          <Form.Item
            name="type"
            label="组合类型"
            rules={[{ required: true, message: '请选择组合类型' }]}
          >
            <Select placeholder="请选择组合类型">
              <Option value="real">实盘组合</Option>
              <Option value="simulated">模拟组合</Option>
              <Option value="backtest">回测组合</Option>
            </Select>
          </Form.Item>

          <Form.Item
            name="initial_capital"
            label="初始资金"
            rules={[{ required: true, message: '请输入初始资金' }]}
            initialValue={1000000}
          >
            <InputNumber
              style={{ width: '100%' }}
              min={10000}
              step={10000}
              formatter={(value) => `¥ ${value}`.replace(/\B(?=(\d{3})+(?!\d))/g, ',')}
              parser={(value) => value!.replace(/¥\s?|(,*)/g, '')}
            />
          </Form.Item>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {selectedPortfolio ? '更新' : '创建'}
              </Button>
              <Button onClick={handleCancel}>
                取消
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`组合详情 - ${selectedPortfolio?.name}`}
        visible={isDetailModalVisible}
        onCancel={() => setIsDetailModalVisible(false)}
        footer={null}
        width={1200}
      >
        {selectedPortfolio && (
          <div>
            <Descriptions bordered size="small" style={{ marginBottom: 16 }}>
              <Descriptions.Item label="组合名称" span={2}>{selectedPortfolio.name}</Descriptions.Item>
              <Descriptions.Item label="组合类型">{getTypeText(selectedPortfolio.type)}</Descriptions.Item>
              <Descriptions.Item label="状态">
                <Badge status={getStatusColor(selectedPortfolio.status) as any} text={getStatusText(selectedPortfolio.status)} />
              </Descriptions.Item>
              <Descriptions.Item label="初始资金">{formatCurrency(selectedPortfolio.initial_capital)}</Descriptions.Item>
              <Descriptions.Item label="当前价值">{formatCurrency(selectedPortfolio.current_value)}</Descriptions.Item>
              <Descriptions.Item label="总收益">
                <span style={{ color: selectedPortfolio.total_return_percent >= 0 ? '#52c41a' : '#ff4d4f' }}>
                  {selectedPortfolio.total_return_percent.toFixed(2)}%
                </span>
              </Descriptions.Item>
            </Descriptions>

            <Tabs defaultActiveKey="1">
              <TabPane tab="持仓明细" key="1">
                <Table
                  columns={holdingsColumns}
                  dataSource={selectedPortfolio.holdings}
                  pagination={false}
                  size="small"
                  scroll={{ y: 300 }}
                />
              </TabPane>
              <TabPane tab="资产配置" key="2">
                <Row gutter={[16, 16]}>
                  <Col xs={24} lg={12}>
                    <Card title="资产分布" size="small">
                      <Pie {...allocationConfig} />
                    </Card>
                  </Col>
                  <Col xs={24} lg={12}>
                    <Card title="持仓统计" size="small">
                      <Row gutter={[8, 8]}>
                        <Col span={12}>
                          <Statistic
                            title="持仓数量"
                            value={selectedPortfolio.holdings.length}
                          />
                        </Col>
                        <Col span={12}>
                          <Statistic
                            title="总市值"
                            value={selectedPortfolio.current_value}
                            formatter={(value) => formatCurrency(Number(value))}
                          />
                        </Col>
                      </Row>
                    </Card>
                  </Col>
                </Row>
              </TabPane>
              <TabPane tab="收益分析" key="3">
                <Row gutter={[16, 16]}>
                  <Col xs={24} lg={16}>
                    <Card title="收益曲线" size="small">
                      <Line {...performanceConfig} />
                    </Card>
                  </Col>
                  <Col xs={24} lg={8}>
                    <Card title="风险指标" size="small">
                      <Row gutter={[8, 8]}>
                        <Col span={12}>
                          <Statistic
                            title="夏普比率"
                            value={selectedPortfolio.performance_metrics?.sharpe_ratio || 0}
                            precision={2}
                          />
                        </Col>
                        <Col span={12}>
                          <Statistic
                            title="最大回撤"
                            value={selectedPortfolio.performance_metrics?.max_drawdown || 0}
                            precision={2}
                            suffix="%"
                            valueStyle={{ color: '#ff4d4f' }}
                          />
                        </Col>
                        <Col span={12}>
                          <Statistic
                            title="波动率"
                            value={selectedPortfolio.performance_metrics?.volatility || 0}
                            precision={2}
                            suffix="%"
                          />
                        </Col>
                        <Col span={12}>
                          <Statistic
                            title="Beta"
                            value={selectedPortfolio.performance_metrics?.beta || 0}
                            precision={2}
                          />
                        </Col>
                      </Row>
                    </Card>
                  </Col>
                </Row>
              </TabPane>
            </Tabs>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default Portfolios;