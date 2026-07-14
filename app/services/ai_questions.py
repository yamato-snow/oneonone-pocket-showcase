"""
1on1ポケット - AI Questions Service
コンディション履歴からAI質問を生成
"""
import json
import logging

from app.models import Condition, Employee
from app.services.llm import get_llm_service

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """あなたは1on1ミーティングの専門家です。
社長が社員との1on1ミーティングで使える質問を提案してください。

以下のルールに従ってください：
1. 質問は3つ提案してください
2. 社員のコンディション履歴を踏まえた質問にしてください
3. オープンな質問（はい/いいえで答えられない質問）にしてください
4. 社員の気持ちや考えを引き出す質問にしてください
5. 具体的で実践的な質問にしてください

回答はJSON形式で、以下の構造にしてください：
{
  "questions": ["質問1", "質問2", "質問3"],
  "context": "質問を提案した背景（1文）"
}
"""


async def generate_questions(
    employee: Employee,
    recent_conditions: list[Condition],
    llm_provider: str | None = None,
) -> dict:
    """
    コンディション履歴からAI質問を生成

    Args:
        employee: 対象の社員
        recent_conditions: 直近のコンディション履歴（最大4件）
        llm_provider: LLMプロバイダー（指定しない場合はデフォルト）

    Returns:
        {"questions": ["質問1", "質問2", "質問3"], "context": "背景"}
    """
    # コンディション情報を整形
    condition_info = _format_conditions(employee.name, recent_conditions)

    # LLMに質問を生成してもらう
    llm = get_llm_service(provider=llm_provider)

    try:
        response = await llm.chat(
            message=condition_info,
            system_prompt=SYSTEM_PROMPT,
        )

        # JSONをパース
        result = _parse_response(response)
        return result

    except Exception as e:
        logger.exception(f"AI question generation failed: {e}")
        # フォールバック質問を返す
        return _get_fallback_questions(employee.name, recent_conditions)


def _format_conditions(employee_name: str, conditions: list[Condition]) -> str:
    """コンディション情報を整形"""
    if not conditions:
        return f"""
社員名: {employee_name}
コンディション履歴: なし（初回の1on1）

初回の1on1なので、社員のことを知るための基本的な質問を提案してください。
"""

    level_labels = {1: "不調", 2: "普通", 3: "好調"}
    history_lines = []

    for c in conditions:
        label = level_labels.get(c.level, "不明")
        comment = f" - {c.comment}" if c.comment else ""
        history_lines.append(f"- {c.week_of}: {label}{comment}")

    history_text = "\n".join(history_lines)

    # 傾向を分析
    levels = [c.level for c in conditions]
    avg_level = sum(levels) / len(levels)
    trend = "安定" if max(levels) - min(levels) <= 1 else "変動あり"

    latest = conditions[0] if conditions else None
    latest_info = ""
    if latest:
        latest_label = level_labels.get(latest.level, "不明")
        latest_comment = f"「{latest.comment}」" if latest.comment else ""
        latest_info = f"直近のコンディション: {latest_label} {latest_comment}"

    return f"""
社員名: {employee_name}
{latest_info}

コンディション履歴（直近4週）:
{history_text}

傾向: {trend}（平均: {avg_level:.1f}）

この情報を踏まえて、1on1で使える質問を提案してください。
"""


def _parse_response(response: str) -> dict:
    """LLMの応答をパース"""
    # JSONブロックを探す
    response = response.strip()

    # ```json ... ``` の形式を処理
    if "```json" in response:
        start = response.find("```json") + 7
        end = response.find("```", start)
        response = response[start:end].strip()
    elif "```" in response:
        start = response.find("```") + 3
        end = response.find("```", start)
        response = response[start:end].strip()

    try:
        result = json.loads(response)
        if "questions" in result and isinstance(result["questions"], list):
            return {
                "questions": result["questions"][:3],  # 最大3つ
                "context": result.get("context", ""),
            }
    except json.JSONDecodeError:
        pass

    # パースに失敗した場合は、テキストから質問を抽出
    lines = response.split("\n")
    questions = []
    for line in lines:
        line = line.strip()
        if line and (line.startswith("1.") or line.startswith("2.") or line.startswith("3.")):
            questions.append(line[2:].strip())
        elif line and line.startswith("-"):
            questions.append(line[1:].strip())

    if questions:
        return {"questions": questions[:3], "context": ""}

    # 最終フォールバック
    return {"questions": [response[:200]], "context": "パースに失敗しました"}


def _get_fallback_questions(employee_name: str, conditions: list[Condition]) -> dict:
    """フォールバック質問を生成"""
    if not conditions:
        return {
            "questions": [
                "最近、仕事で楽しいと感じる瞬間はどんな時ですか？",
                "今後チャレンジしてみたいことはありますか？",
                "私にサポートしてほしいことがあれば教えてください。",
            ],
            "context": "初回の1on1のため、基本的な質問を提案しています。",
        }

    latest = conditions[0]
    if latest.level == 1:  # 不調
        return {
            "questions": [
                "最近、負担に感じていることはありますか？",
                "体調面で気になることはありますか？",
                "何かあればいつでも相談してください。今、話したいことはありますか？",
            ],
            "context": f"{employee_name}さんのコンディションが不調のため、ケアを重視した質問を提案しています。",
        }
    elif latest.level == 3:  # 好調
        return {
            "questions": [
                "最近、うまくいっていることを教えてください。",
                "その好調を維持するために意識していることはありますか？",
                "今後、さらに挑戦したいことはありますか？",
            ],
            "context": f"{employee_name}さんのコンディションが好調のため、ポジティブな質問を提案しています。",
        }
    else:  # 普通
        return {
            "questions": [
                "最近の仕事で印象に残っていることはありますか？",
                "もっと良くなるためにできることは何だと思いますか？",
                "私に期待することがあれば教えてください。",
            ],
            "context": "定期的な1on1のため、バランスの取れた質問を提案しています。",
        }
