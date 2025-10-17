import React, { useState, useEffect } from 'react';
import { Card, Table, Button, Space, Tag, Modal, Form, Input, Select, InputNumber, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, PlayCircleOutlined, PauseCircleOutlined } from '@ant-design/icons';
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import { fetchStrategies, createStrategy, updateStrategy, deleteStrategy } from '../store/slices/strategySlice';
import './Strategies.css';

const { TextArea } = Input;
const { Option } = Select;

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

const Strategies: React.FC = () => {
  const dispatch = useAppDispatch();
  const { strategies, loading } = useAppSelector((state) => state.strategies);
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [editingStrategy, setEditingStrategy] = useState<Strategy | null>(null);
  const [form] = Form.useForm();

  useEffect(() => {
    dispatch(fetchStrategies());
  }, [dispatch]);

  const showModal = (strategy?: Strategy) => {
    if (strategy) {
      setEditingStrategy(strategy);
      form.setFieldsValue({
        name: strategy.name,
        description: strategy.description,
        type: strategy.type,
        code: strategy.code,
        parameters: JSON.stringify(strategy.parameters, null, 2),
      });
    } else {
      setEditingStrategy(null);
      form.resetFields();
    }
    setIsModalVisible(true);
  };

  const handleCancel = () => {
    setIsModalVisible(false);
    setEditingStrategy(null);
    form.resetFields();
  };

  const handleSubmit = async (values: any) => {
    try {
      const strategyData = {
        ...values,
        parameters: JSON.parse(values.parameters || '{}'),
      };

      if (editingStrategy) {
        await dispatch(updateStrategy({ id: editingStrategy.id, data: strategyData })).unwrap();
        message.success('策略更新成功');
      } else {
        await dispatch(createStrategy(strategyData)).unwrap();
        message.success('策略创建成功');
      }
      setIsModalVisible(false);
      form.resetFields();
    } catch (error) {
      message.error('操作失败');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await dispatch(deleteStrategy(id)).unwrap();
      message.success('策略删除成功');
    } catch (error) {
      message.error('删除失败');
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'active': return 'green';
      case 'running': return 'blue';
      case 'error': return 'red';
      default: return 'default';
    }
  };

  const getStatusText = (status: string) => {
    switch (status) {
      case 'active': return '活跃';
      case 'inactive': return '未激活';
      case 'running': return '运行中';
      case 'error': return '错误';
      default: return status;
    }
  };

  const columns = [
    {
      title: '策略名称',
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
      width: 100,
      render: (type: string) => (
        <Tag color="blue">{type}</Tag>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (status: string) => (
        <Tag color={getStatusColor(status)}>{getStatusText(status)}</Tag>
      ),
    },
    {
      title: '总收益',
      dataIndex: ['performance_metrics', 'total_return'],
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
      dataIndex: ['performance_metrics', 'sharpe_ratio'],
      key: 'sharpe_ratio',
      width: 100,
      render: (value: number) => value?.toFixed(2) || '-',
    },
    {
      title: '最大回撤',
      dataIndex: ['performance_metrics', 'max_drawdown'],
      key: 'max_drawdown',
      width: 100,
      render: (value: number) => (
        <span style={{ color: '#ff4d4f' }}>
          {value ? `${value.toFixed(2)}%` : '-'}
        </span>
      ),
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
      width: 200,
      render: (_: any, record: Strategy) => (
        <Space size="small">
          <Button
            type="link"
            icon={<PlayCircleOutlined />}
            size="small"
            disabled={record.status === 'running'}
          >
            运行
          </Button>
          <Button
            type="link"
            icon={<EditOutlined />}
            size="small"
            onClick={() => showModal(record)}
          >
            编辑
          </Button>
          <Popconfirm
            title="确定删除该策略?"
            onConfirm={() => handleDelete(record.id)}
            okText="确定"
            cancelText="取消"
          >
            <Button
              type="link"
              danger
              icon={<DeleteOutlined />}
              size="small"
            >
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div className="strategies-container">
      <Card
        title="策略管理"
        extra={
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => showModal()}
          >
            新建策略
          </Button>
        }
      >
        <Table
          columns={columns}
          dataSource={strategies}
          loading={loading}
          rowKey="id"
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showTotal: (total) => `共 ${total} 条策略`,
          }}
          scroll={{ x: 1200 }}
        />
      </Card>

      <Modal
        title={editingStrategy ? '编辑策略' : '新建策略'}
        visible={isModalVisible}
        onCancel={handleCancel}
        footer={null}
        width={800}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
        >
          <Form.Item
            name="name"
            label="策略名称"
            rules={[{ required: true, message: '请输入策略名称' }]}
          >
            <Input placeholder="请输入策略名称" />
          </Form.Item>

          <Form.Item
            name="description"
            label="策略描述"
            rules={[{ required: true, message: '请输入策略描述' }]}
          >
            <TextArea rows={3} placeholder="请输入策略描述" />
          </Form.Item>

          <Form.Item
            name="type"
            label="策略类型"
            rules={[{ required: true, message: '请选择策略类型' }]}
          >
            <Select placeholder="请选择策略类型">
              <Option value="momentum">动量策略</Option>
              <Option value="mean_reversion">均值回归</Option>
              <Option value="arbitrage">套利策略</Option>
              <Option value="ml">机器学习</Option>
              <Option value="custom">自定义</Option>
            </Select>
          </Form.Item>

          <Form.Item
            name="code"
            label="策略代码"
            rules={[{ required: true, message: '请输入策略代码' }]}
          >
            <TextArea
              rows={10}
              placeholder="请输入Python策略代码"
              style={{ fontFamily: 'monospace' }}
            />
          </Form.Item>

          <Form.Item
            name="parameters"
            label="策略参数 (JSON格式)"
          >
            <TextArea
              rows={4}
              placeholder='请输入策略参数，例如：\n{\n  "lookback_period": 20,\n  "threshold": 0.02\n}'
              style={{ fontFamily: 'monospace' }}
            />
          </Form.Item>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {editingStrategy ? '更新' : '创建'}
              </Button>
              <Button onClick={handleCancel}>取消</Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default Strategies;