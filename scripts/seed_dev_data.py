#!/usr/bin/env python3
"""
開発用初期データを投入するスクリプト
Usage:
  docker compose exec app python scripts/seed_dev_data.py         # 新規投入
  docker compose exec app python scripts/seed_dev_data.py --reset # リセット＆再投入
"""
import asyncio
import random
import sys
import uuid
from datetime import date, timedelta

from sqlalchemy import delete, select

from app.core.database import async_session_maker
from app.models import Boss, Company, Condition, Employee, OneOnOne


async def reset_dev_data():
    """開発用データをリセット"""
    async with async_session_maker() as db:
        # 依存関係の順序で削除
        await db.execute(delete(OneOnOne))
        await db.execute(delete(Condition))
        await db.execute(delete(Employee))
        await db.execute(delete(Boss))
        await db.execute(delete(Company))
        await db.commit()
        print("🗑️ 既存データを削除しました")


def get_week_start(target_date: date | None = None) -> date:
    """指定日の週の月曜日を取得"""
    if target_date is None:
        target_date = date.today()
    days_since_monday = target_date.weekday()
    return target_date - timedelta(days=days_since_monday)


async def seed_dev_data():
    """開発用の初期データを投入"""
    async with async_session_maker() as db:
        # 既存データをチェック
        result = await db.execute(select(Company).limit(1))
        if result.scalar_one_or_none():
            print("✅ 既に開発データが存在します")
            return

        today = date.today()
        comments = ["特になし", "少し疲れ気味", "調子良いです！", "プロジェクト順調", None]
        total_condition_count = 0
        total_one_on_one_count = 0

        # 複数の会社を作成
        companies_data = [
            {"name": "株式会社テックスタート", "boss_name": "田中 太郎", "boss_email": "tanaka@example.com", "employee_count": 3},
            {"name": "合同会社イノベーション", "boss_name": "佐藤 花子", "boss_email": "sato@example.com", "employee_count": 2},
            {"name": "有限会社クリエイト", "boss_name": "鈴木 一郎", "boss_email": "suzuki@example.com", "employee_count": 4},
        ]

        employee_names = [
            "山田 健太", "高橋 美咲", "伊藤 翔", "渡辺 真理",
            "小林 大輔", "加藤 さくら", "吉田 拓也", "山本 愛",
            "中村 隼人",
        ]
        employee_name_idx = 0

        for company_idx, company_data in enumerate(companies_data):
            # 会社を作成
            company_id = uuid.uuid4()
            company = Company(
                id=company_id,
                name=company_data["name"],
                status="active",
            )
            db.add(company)

            # 社長（Boss）を作成
            boss_id = uuid.uuid4()
            boss = Boss(
                id=boss_id,
                company_id=company_id,
                firebase_uid=f"dev-boss-uid-{company_idx + 1}",
                name=company_data["boss_name"],
                email=company_data["boss_email"],
                notify_type="email",
            )
            db.add(boss)

            # 社員を作成
            employee_ids = []
            for i in range(company_data["employee_count"]):
                emp_id = uuid.uuid4()
                employee_ids.append(emp_id)
                emp_name = employee_names[employee_name_idx % len(employee_names)]
                employee = Employee(
                    id=emp_id,
                    company_id=company_id,
                    firebase_uid=f"dev-employee-uid-{company_idx + 1}-{i + 1}",
                    name=emp_name,
                    email=f"employee{company_idx + 1}_{i + 1}@example.com",
                    status="active",
                )
                db.add(employee)
                employee_name_idx += 1

            # 各社員に過去4週分のコンディションを作成
            for emp_id in employee_ids:
                for weeks_ago in range(4):
                    week_of = get_week_start(today - timedelta(weeks=weeks_ago))
                    condition = Condition(
                        id=uuid.uuid4(),
                        employee_id=emp_id,
                        level=random.choice([1, 2, 2, 3, 3]),  # 2,3が多め
                        comment=random.choice(comments),
                        week_of=week_of,
                    )
                    db.add(condition)
                    total_condition_count += 1

            # 1on1記録を作成
            for emp_id in employee_ids:
                for weeks_ago in [1, 3]:  # 1週間前と3週間前
                    oo = OneOnOne(
                        id=uuid.uuid4(),
                        boss_id=boss_id,
                        employee_id=emp_id,
                        ai_questions='["最近の調子はどうですか？", "困っていることはありますか？", "今後の目標は？"]',
                        memo="1on1メモ: 順調に進んでいる様子。",
                        conducted_at=today - timedelta(weeks=weeks_ago),
                    )
                    db.add(oo)
                    total_one_on_one_count += 1

            print(f"   会社: {company_data['name']}")
            print(f"     社長: {company_data['boss_name']} ({company_data['boss_email']})")
            print(f"     社員: {company_data['employee_count']}名")

        await db.commit()
        print("\n✅ 開発用データを投入しました")
        print(f"   会社数: {len(companies_data)}")
        print(f"   社長数: {len(companies_data)}")
        print(f"   社員数: {sum(c['employee_count'] for c in companies_data)}名")
        print(f"   コンディション: {total_condition_count}件")
        print(f"   1on1記録: {total_one_on_one_count}件")


async def main():
    """メイン処理"""
    if "--reset" in sys.argv:
        await reset_dev_data()
    await seed_dev_data()


if __name__ == "__main__":
    asyncio.run(main())
