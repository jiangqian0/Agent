#!/bin/bash

set -e

echo "=========================================="
echo "   AI Agent System 部署脚本"
echo "=========================================="

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# 检查 Docker
check_docker() {
    echo -e "${YELLOW}检查 Docker...${NC}"
    if ! command -v docker &> /dev/null; then
        echo -e "${RED}错误: Docker 未安装${NC}"
        exit 1
    fi
    if ! command -v docker-compose &> /dev/null && ! docker-compose version &> /dev/null; then
        echo -e "${RED}错误: Docker Compose 未安装${NC}"
        exit 1
    fi
    echo -e "${GREEN}Docker 检查通过${NC}"
}

# 检查 .env 文件
check_env() {
    echo -e "${YELLOW}检查环境配置文件...${NC}"
    if [ ! -f "backend/.env" ]; then
        if [ -f "backend/.env.example" ]; then
            echo -e "${YELLOW}未找到 .env 文件，正在从 .env.example 创建...${NC}"
            cp backend/.env.example backend/.env
            echo -e "${RED}请编辑 backend/.env 文件配置数据库密码和 API Key${NC}"
            exit 1
        else
            echo -e "${RED}错误: 未找到 backend/.env 或 backend/.env.example${NC}"
            exit 1
        fi
    fi
    echo -e "${GREEN}.env 文件检查通过${NC}"
}

# 拉取最新代码（可选）
pull_code() {
    echo -e "${YELLOW}是否拉取最新代码？[y/N]${NC}"
    read -r pull_answer
    if [[ "$pull_answer" =~ ^[Yy]$ ]]; then
        if command -v git &> /dev/null; then
            echo -e "${YELLOW}拉取最新代码...${NC}"
            git pull
        else
            echo -e "${RED}Git 未安装，跳过${NC}"
        fi
    fi
}

# 构建并启动
deploy() {
    echo -e "${YELLOW}构建并启动容器...${NC}"

    if docker-compose up -d --build; then
        echo -e "${GREEN}部署成功！${NC}"
    else
        echo -e "${RED}部署失败，请检查日志${NC}"
        docker-compose logs
        exit 1
    fi
}

# 查看状态
show_status() {
    echo -e "\n${YELLOW}容器状态:${NC}"
    docker-compose ps

    echo -e "\n${YELLOW}健康检查:${NC}"
    sleep 5
    if curl -f http://localhost:8000/health &> /dev/null; then
        echo -e "${GREEN}后端服务正常${NC}"
    else
        echo -e "${RED}后端服务异常${NC}"
    fi
}

# 查看日志
show_logs() {
    echo -e "${YELLOW}查看最近日志 (Ctrl+C 退出):${NC}"
    docker-compose logs -f
}

# 停止服务
stop() {
    echo -e "${YELLOW}停止服务...${NC}"
    docker-compose down
    echo -e "${GREEN}已停止${NC}"
}

# 显示帮助
show_help() {
    echo "用法: $0 [命令]"
    echo ""
    echo "命令:"
    echo "  deploy    部署服务"
    echo "  start     启动服务"
    echo "  stop      停止服务"
    echo "  restart   重启服务"
    echo "  logs      查看日志"
    echo "  status    查看状态"
    echo "  help      显示帮助"
    echo ""
}

# 主逻辑
case "${1:-deploy}" in
    deploy)
        check_docker
        check_env
        pull_code
        deploy
        show_status
        ;;
    start)
        docker-compose start
        ;;
    stop)
        stop
        ;;
    restart)
        docker-compose restart
        ;;
    logs)
        show_logs
        ;;
    status)
        show_status
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        echo -e "${RED}未知命令: $1${NC}"
        show_help
        exit 1
        ;;
esac
