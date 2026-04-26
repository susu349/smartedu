# SmartEdu Makefile
# 便捷开发命令

.PHONY: help install install-dev test lint format run run-dev clean

help:  ## 显示帮助
	@echo "SmartEdu Makefile"
	@echo ""
	@echo "可用命令："
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ========== 安装 ==========

install:  ## 安装生产依赖
	pip install -e .

install-dev:  ## 安装开发依赖
	pip install -e ".[dev]"

# ========== 代码质量 ==========

test:  ## 运行测试
	pytest tests/ -v

test-cov:  ## 运行测试并生成覆盖率报告
	pytest tests/ --cov=app --cov-report=html
	@echo "覆盖率报告: htmlcov/index.html"

lint:  ## 代码检查
	ruff check app/ tests/ scripts/

lint-fix:  ## 自动修复
	ruff check app/ tests/ scripts/ --fix

format:  ## 代码格式化
	ruff format app/ tests/ scripts/

type-check:  ## 类型检查
	mypy app/

# ========== 运行 ==========

run:  ## 运行服务
	python app/main.py

run-dev:  ## 开发模式运行（自动重载）
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# ========== 数据库 ==========

db-up:  ## 启动数据库
	docker-compose up -d mysql

db-down:  ## 停止数据库
	docker-compose down mysql

# ========== 清理 ==========

clean:  ## 清理临时文件
	find . -type d -name __pycache__ -prune -exec rm -rf {} \;
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache
	rm -rf htmlcov
	rm -rf .ruff_cache
	rm -f .coverage
	rm -f coverage.xml
	@echo "清理完成"

# ========== 流水线示例 ==========

demo-all:  ## 运行完整流水线（需指定 PDF 路径）
	@echo "使用方法：make demo-all PDF=/path/to/book.pdf"
	@if [ -z "$(PDF)" ]; then echo "请指定 PDF"; exit 1; fi
	python scripts/run_pipeline.py $(PDF)
