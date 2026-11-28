# 议决时锁台（voteseal）

**所属领域：其它垂类行业 · 子方向：web3 区块链 链上治理**

全栈产品：议事会与委托算力 → 投票权快照封存 → 提案起草与公示 → 投票与法定人数 → 时锁排队 → 链上执行回执 → 监护否决 → 审计与争用锁。

## 骨架一句话

DAO 议决台按议事会与委托算力冻结投票权快照，提案过法定人数后进入时锁队列，到期方可写入执行回执，监护否决与争用锁贯穿升正路径。

## H3 切口候选（写路径互斥 · 须择一）

1. **快照封存**：同事务写入正式快照行并冻结算力表，或只写影子快照、升正时原子落正式区。
2. **时锁入队**：提案通过后同事务写正式时锁队列，或影子入队草案确认后原子升正。
3. **执行落账**：到期执行同事务写正式执行回执并改提案状态，或影子执行草案升正。

正确性口径只能走甲乙中的一种且两边不得混用。

## 一键起环境

```bash
docker compose up -d --build
```

浏览器：http://localhost:12140

- `admin` / `admin123`（管理员）
- `delegate` / `delegate123`（委托人）
- `guardian` / `guardian123`（监护）
- `viewer` / `viewer123`（只读）

## 本地开发

```powershell
cd projects/20-voteseal
$env:PYTHONPATH="backend"
python -m uvicorn app:app --app-dir backend --reload --port 8140
python -m pytest
python scripts/count_loc.py
```

## 空桩

- 一层 RPC 桥（`l1_rpc`）
- 链下 Snapshot 预言机（`snapshot_oracle`）

接口固定返回 501，题面可点名。
