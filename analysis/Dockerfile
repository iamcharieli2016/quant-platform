FROM jupyter/datascience-notebook:latest

USER root

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    postgresql-client \
    redis-tools \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /home/jovyan/work

# 安装Python依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制Jupyter配置
COPY jupyter_config.py /home/jovyan/.jupyter/jupyter_notebook_config.py

# 复制分析脚本
COPY notebooks ./notebooks
COPY scripts ./scripts
COPY utils ./utils

# 设置权限
RUN chown -R jovyan:users /home/jovyan/work

USER jovyan

# 设置环境变量
ENV JUPYTER_ENABLE_LAB=yes

# 启动Jupyter Lab
CMD ["jupyter", "lab", "--ip=0.0.0.0", "--port=8888", "--no-browser", "--allow-root"]