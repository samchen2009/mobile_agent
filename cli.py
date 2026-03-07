# 兼容入口：mobile_agent_cli 为正式 CLI 名称
from mobile_agent.mobile_agent_cli import main

if __name__ == "__main__":
    import sys
    sys.exit(main())
