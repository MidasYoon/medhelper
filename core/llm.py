import os

from langchain_aws import ChatBedrockConverse


def get_llm(max_token: int = 512, temperature: float = 0.0):
    # 판정 문구를 바꾸지 않아야 하므로 기본 temperature 0.0 (계획서 9-2)
    return ChatBedrockConverse(
        model=os.getenv("BEDROCK_MODEL_ID", "global.amazon.nova-2-lite-v1:0"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "ap-northeast-2"),
        max_tokens=max_token,
        temperature=temperature,
    )
