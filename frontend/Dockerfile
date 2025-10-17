FROM node:18-alpine

# 设置工作目录
WORKDIR /app

# 安装全局工具
RUN npm install -g serve

# 复制依赖文件
COPY package*.json ./

# 安装依赖
RUN npm ci --only=production

# 复制应用代码
COPY . .

# 构建应用
RUN npm run build

# 设置环境变量
ENV NODE_ENV=production

# 健康检查
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:3000 || exit 1

# 暴露端口
EXPOSE 3000

# 运行应用
CMD ["serve", "-s", "build", "-l", "3000"]