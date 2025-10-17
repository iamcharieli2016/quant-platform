import React, { useState, useEffect } from 'react';
import { Card, Table, Button, Space, Tag, Modal, Form, Select, DatePicker, InputNumber, message, Progress, Row, Col, Statistic } from 'antd';
import { PlusOutlined, EyeOutlined, DeleteOutlined, PlayCircleOutlined, StopOutlined } from '@ant-design/icons';
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import { fetchBacktests, createBacktest, deleteBacktest, stopBacktest } from '../store/slices/backtestSlice';
import { Line, Area, Column } from '@ant-design/charts';
import { formatCurrency, formatPercent, formatNumber } from '../utils/formatters';
import './Backtests.css';

const { RangePicker } = DatePicker;
const { Option } = Select;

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

const Backtests: React.FC = () => {
  const dispatch = useAppDispatch();
  const { backtests, loading, strategies } = useAppSelector((state) => state.backtests);
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [selectedBacktest, setSelectedBacktest] = useState<Backtest | null>(null);
  const [isDetailModalVisible, setIsDetailModalVisible] = useState(false);
  const [form] = Form.useForm();

  useEffect(() => {
    dispatch(fetchBacktests());
  }, [dispatch]);

  const showModal = () => {
    setIsModalVisible(true);
  };

  const handleCancel = () => {
    setIsModalVisible(false);
    form.resetFields();
  };

  const handleSubmit = async (values: any) => {
    try {
      const backtestData = {
        ...values,
        start_date: values.dateRange[0].format('YYYY-MM-DD'),
        end_date: values.dateRange[1].format('YYYY-MM-DD'),
      };

      await dispatch(createBacktest(backtestData)).unwrap();
      message.success('回测创建成功');
      setIsModalVisible(false);
      form.resetFields();
    } catch (error) {
      message.error('创建回测失败');
    }
  };

  const handleViewDetails = (backtest: Backtest) => {
    setSelectedBacktest(backtest);
    setIsDetailModalVisible(true);
  };

  const handleDelete = async (id: number) => {
    try {
      await dispatch(deleteBacktest(id)).unwrap();
      message.success('回测删除成功');
    } catch (error) {
      message.error('删除失败');
    }
  };

  const handleStop = async (id: number) => {
    try {
      await dispatch(stopBacktest(id)).unwrap();
      message.success('回测已停止');
    } catch (error) {
      message.error('停止失败');
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed': return 'green';
      case 'running': return 'blue';
      case 'failed': return 'red';
      case 'stopped': return 'orange';
      default: return 'default';
    }
  };

  const getStatusText = (status: string) => {
    switch (status) {
      case 'pending': return '等待中';
      case 'running': return '运行中';
      case 'completed': return '已完成';
      case 'failed': return '失败';
      case 'stopped': return '已停止';
      default: return status;
    }
  };

  const columns = [
    {
      title: '回测名称',
      dataIndex: 'name',
      key: 'name',
      width: 150,
    },
    {
      title: '策略',
      dataIndex: 'strategy_name',
      key: 'strategy_name',
      width: 120,
    },
    {
      title: '回测期间',
      key: 'period',
      width: 200,
      render: (_: any, record: Backtest) => (
        <span>
          {record.start_date} 至 {record.end_date}
        </span>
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
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (status: string, record: Backtest) => (
        <div>
          <Tag color={getStatusColor(status)}>{getStatusText(status)}</Tag>
          {status === 'running' && (
            <Progress
              percent={record.progress}
              size="small"
              status="active"
              style={{ marginTop: 4, width: 80 }}
            />
          )}
        </div>
      ),
    },
    {
      title: '总收益',
      dataIndex: ['results', 'total_return'],
      key: 'total_return',
      width: 100,
      render: (value: number) => (
        <span style={{ color: value >= 0 ? '#52c41a' : '#ff4d4f' }}>
          {value ? `${value.toFixed(2)}%` : '-'}
        </span>
      ),
    },
    {
      title: '夏普比率',
      dataIndex: ['results', 'sharpe_ratio'],
      key: 'sharpe_ratio',
      width: 100,
      render: (value: number) => value?.toFixed(2) || '-',
    },
    {
      title: '最大回撤',
      dataIndex: ['results', 'max_drawdown'],
      key: 'max_drawdown',
      width: 100,
      render: (value: number) => (
        <span style={{ color: '#ff4d4f' }}>
          {value ? `${value.toFixed(2)}%` : '-'}
        </span>
      ),
    },
    {
      title: '交易次数',
      dataIndex: ['results', 'total_trades'],
      key: 'total_trades',
      width: 100,
      render: (value: number) => value || '-',
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (text: string) => new Date(text).toLocaleString(),
    },
    {
      title: '操作',
      key: 'action',
      width: 150,
      render: (_: any, record: Backtest) => (
        <Space size="small">
          <Button
            type="link"
            icon={<EyeOutlined />}
            size="small"
            onClick={() => handleViewDetails(record)}
          >
            查看
          </Button>
          {record.status === 'running' && (
            <Button
              type="link"
              icon={<StopOutlined />}
              size="small"
              danger
              onClick={() => handleStop(record.id)}
            >
              停止
            </Button>
          )}
          <Button
            type="link"
            icon={<DeleteOutlined />}
            size="small"
            danger
            onClick={() => handleDelete(record.id)}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ];

  const performanceConfig = selectedBacktest?.results?.equity_curve ? {
    data: selectedBacktest.results.equity_curve,
    xField: 'date',
    yField: 'value',
    smooth: true,
    height: 300,
    color: '#1890ff',
    areaStyle: {
      fill: 'l(270) 0:#ffffff 0.5:#7ec2f3 1:#1890ff',
    },
  } : null;

  const monthlyReturnsConfig = selectedBacktest?.results ? {
    data: [
      { month: '1月', return: 2.5 },
      { month: '2月', return: -1.2 },
      { month: '3月', return: 3.8 },
      { month: '4月', return: 0.5 },
      { month: '5月', return: -2.1 },
      { month: '6月', return: 1.9 },
      { month: '7月', return: 2.2 },
      { month: '8月', return: -0.8 },
      { month: '9月', return: 1.5 },
      { month: '10月', return: 3.1 },
      { month: '11月', return: -1.5 },
      { month: '12月', return: 2.8 },
    ],
    xField: 'month',
    yField: 'return',
    colorField: 'return',
    color: ({ return: value }: { return: number }) => {
      if (value >= 2) return '#52c41a';
      if (value >= 0) return '#faad14';
      return '#ff4d4f';
    },
    label: {
      position: 'top' as const,
      content: ({ return: value }: { return: number }) => `${value}%`,
    },
    height: 300,
  } : null;

  return (
    <div className="backtests-container">
      <Card
        title="回测管理"
        extra={
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={showModal}
          >
            新建回测
          </Button>
        }
      >
        <Table
          columns={columns}
          dataSource={backtests}
          loading={loading}
          rowKey="id"
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showTotal: (total) => `共 ${total} 条回测`,
          }}
          scroll={{ x: 1400 }}
        />
      </Card>

      <Modal
        title="新建回测"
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
            label="回测名称"
            rules={[{ required: true, message: '请输入回测名称' }]}
          >
            <Input placeholder="请输入回测名称" />
          </Form.Item>

          <Form.Item
            name="strategy_id"
            label="选择策略"
            rules={[{ required: true, message: '请选择策略' }]}
          >
            <Select placeholder="请选择策略">
              {strategies.map((strategy) => (
                <Option key={strategy.id} value={strategy.id}>
                  {strategy.name}
                </Option>
              ))}
            </Select>
          </Form.Item>

          <Form.Item
            name="dateRange"
            label="回测期间"
            rules={[{ required: true, message: '请选择回测期间' }]}
          >
            <RangePicker
              style={{ width: '100%' }}
              format="YYYY-MM-DD"
              placeholder={['开始日期', '结束日期']}
            />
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
                创建回测
              </Button>
              <Button onClick={handleCancel}>
                取消
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`回测详情 - ${selectedBacktest?.name}`}
        visible={isDetailModalVisible}
        onCancel={() => setIsDetailModalVisible(false)}
        footer={null}
        width={1200}
      >
        {selectedBacktest?.results && (
          <div>
            <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
              <Col xs={12} sm={6}>
                <Statistic
                  title="总收益"
                  value={selectedBacktest.results.total_return}
                  precision={2}
                  valueStyle={{ color: selectedBacktest.results.total_return >= 0 ? '#52c41a' : '#ff4d4f' }}
                  suffix="%"
                />
              </Col>
              <Col xs={12} sm={6}>
                <Statistic
                  title="年化收益"
                  value={selectedBacktest.results.annual_return}
                  precision={2}
                  valueStyle={{ color: selectedBacktest.results.annual_return >= 0 ? '#52c41a' : '#ff4d4f' }}
                  suffix="%"
                />
              </Col>
              <Col xs={12} sm={6}>
                <Statistic
                  title="夏普比率"
                  value={selectedBacktest.results.sharpe_ratio}
                  precision={2}
                />
              </Col>
              <Col xs={12} sm={6}>
                <Statistic
                  title="最大回撤"
                  value={selectedBacktest.results.max_drawdown}
                  precision={2}
                  valueStyle={{ color: '#ff4d4f' }}
                  suffix="%"
                />
              </Col>
            </Row>

            <Row gutter={[16, 16]}>
              <Col xs={24} lg={12}>
                <Card title="收益曲线" size="small">
                  {performanceConfig && <Area {...performanceConfig} />}
                </Card>
              </Col>
              <Col xs={24} lg={12}>
                <Card title="月度收益" size="small">
                  {monthlyReturnsConfig && <Column {...monthlyReturnsConfig} />}
                </Card>
              </Col>
            </Row>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default Backtests;