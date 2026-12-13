# llmclient

OpenAI 호환 `POST {base_url}/chat/completions`를 부르는 재사용 동기 클라이언트다. 비전 입력(data URL 이미지), JSON 모드와 `response_format` 거부 시 폴백, 429·5xx·전송 오류 재시도, 토큰·이미지 사용량과 원가 계산, 캐시 훅, 호출 기록 훅, 예산 가드를 한다.
전역 설정을 읽지 않고 키·URL·모델·단가·한도를 모두 인자로 받는다. 프로젝트 코드(`app.*`)를 import하지 않는다. 의존성은 `httpx` 하나다.

| 모듈 | 내용 |
| --- | --- |
| `llmclient.client` | `LLMClient.chat_json`, `make_client`, `ChatResult`, `CallRecord`, `CallRecorder` |
| `llmclient.messages` | `system_message`, `user_message`, `text_part`, `image_part`, `image_data_url`, `count_images` |
| `llmclient.jsonparse` | `unfence`, `parse_json` |
| `llmclient.cache` | `cache_key`, `CacheStore`, `MemoryCache` |
| `llmclient.budget` | `BudgetGuard`, `BudgetExceeded` |
| `llmclient.pricing` | `Pricing`, `Usage` |

## 설치

```bash
pip install -e libs/llmclient
pip install -e 'libs/llmclient[test]'
```

## 사용 예

```python
from llmclient import BudgetGuard, MemoryCache, Pricing, image_part, make_client, system_message, user_message

client = make_client(
    settings.llm_base_url,
    settings.llm_api_key,
    settings.llm_model_name,
    pricing=Pricing(input_per_mtok=1400, output_per_mtok=7000, per_image=0),
    cache=MemoryCache(),
    recorder=recorder,
    budget=BudgetGuard(max_calls=40, max_tokens=200_000, allow=lambda: monthly_spent() < monthly_budget()),
    proxy="http://egress-proxy:3128",
)
if client is None:
    ...

with client:
    result = client.chat_json(
        [
            system_message("Pick the Figma frame that matches the screenshot. Reply JSON."),
            user_message("candidates: 1:2, 1:3, 1:4", image_part(screen_webp), image_part(frame_webp)),
        ],
        purpose="match",
        prompt_version="match-v1",
        max_tokens=200,
        cache_inputs=[screen_hash, frame_hash, "1:2,1:3,1:4"],
    )
if result.status == "ok":
    result.data
result.usage, result.cost_micro, result.latency_ms, result.cache_hit, result.error
```

- `make_client`는 키·URL·모델 중 하나라도 비어 있으면 `None`을 돌려준다. 이때 LLM 단계를 끄고 규칙 결과만 쓴다.
- `chat_json`은 예외를 던지지 않는다. 결과는 `status`로 본다. 잘못된 인자(`max_tokens <= 0`, 빈 `purpose`·`messages`)만 `ValueError`.

| `status` | 언제 | `data` |
| --- | --- | --- |
| `ok` | JSON 파싱 성공, 또는 캐시 적중(`cache_hit=True`, `usage`·`cost_micro` 0) | 파싱 결과 |
| `budget_exceeded` | 예산 가드가 막음. HTTP 호출 없음 | `None` |
| `error` | 재시도 소진, 4xx, 연결·타임아웃, 응답 형태 이상 | `None` |
| `invalid_json` | 응답은 왔지만 JSON을 못 찾음. `text`에 원문, 토큰·원가는 계산됨 | `None` |

- 요청 본문: `model`, `messages`, `max_tokens`, `temperature`(기본 0), `response_format={"type": "json_object"}`(`json_mode=True`일 때).
- 프로바이더가 `response_format`을 거부하면(400·422이고 본문에 `response_format`·`json_object`·`json mode`) 같은 요청을 `response_format` 없이 한 번 더 보낸다. 응답은 항상 `parse_json`으로 읽는다: 그대로 `json.loads` → ```` ```json ```` 펜스 안 → 앞뒤 잡문 속 첫 균형 `{…}`·`[…]` 블록 순서.
- 이미지는 `image_part(data, mime="image/webp", detail=None)`가 `data:image/webp;base64,...` URL로 넣는다. `Usage.image_count`는 메시지의 `image_url` 파트 수다.
- 환경 변수 프록시는 읽지 않는다(`trust_env=False`). 프록시는 `proxy` 인자로만 지정한다. API 키는 `repr`·`error` 문자열에 나오지 않는다.

## 재시도

- 대상: 429, 5xx, 연결 오류, 타임아웃, 그리고 HTTP 200인데 본문이 `{"error": {"code": 429 또는 5xx}}`인 응답. 그 밖의 4xx는 재시도하지 않는다.
- 대기: `Retry-After` 헤더 → 본문 `error.metadata`의 `retry_after`·`retry_after_ms`·`headers.Retry-After`·`headers.X-RateLimit-Reset`(epoch ms) → 지수 백오프 `backoff_base_s * 2^n` 순서. 어느 값이든 `backoff_max_s`를 넘지 않는다.
- 재시도는 기록 1건으로 합산한다. 지연은 전체 시간, 토큰은 마지막 응답 기준이다.
- 소진되면 `status="error"`. 429는 `error`가 `rate_limited: http 429: ...`, 본문 `error.metadata.limit_source`에 `upstream`이 들어 있으면(OpenRouter 공용 풀) `rate_limited:upstream: http 429: ...`로 시작한다.

## 원가 단위

`Pricing.cost_micro(usage)`는 `input_tokens * input_per_mtok + output_tokens * output_per_mtok + image_count * per_image * 1_000_000`을 반올림한 정수다. 단가를 원(1M 토큰당 원, 이미지당 원)으로 주면 결과는 micro-KRW(백만분의 1원)다. 통화는 따지지 않는다.

## 캐시 훅

`cache_inputs`를 넘긴 호출만 캐시를 쓴다. 키는 `cache_key(purpose, prompt_version, cache_inputs, model)`(sha256 hex)이고 `ChatResult.key`·`CallRecord.key`에도 들어간다. 입력 순서·bytes/str 구분·모델·프롬프트 버전이 바뀌면 키가 바뀐다. 이미지 원본 대신 해시를 넣어도 된다.
`status="ok"`인 파싱 결과만 저장한다. 캐시 읽기·쓰기 예외는 삼키고 미스로 본다.

```python
class DbCache:
    def __init__(self, session_factory):
        self.session_factory = session_factory

    def get(self, key):
        with self.session_factory() as session:
            row = session.get(LlmCache, key)
            return row.response if row else None

    def set(self, key, value):
        with self.session_factory() as session, session.begin():
            session.merge(LlmCache(key=key, response=value))
```

## 기록 훅

`chat_json` 호출 1회당 `CallRecord` 1건을 `recorder.record`로 넘긴다(캐시 적중·예산 초과·오류 포함). 필드: `purpose`, `model`, `usage`, `cost_micro`, `latency_ms`, `cache_hit`, `status`, `error`, `key`, `provider_cost`, `prompt_version`. 기록 훅의 예외는 삼킨다.

```python
class DbRecorder:
    def __init__(self, session_factory, run_id):
        self.session_factory = session_factory
        self.run_id = run_id

    def record(self, record):
        with self.session_factory() as session, session.begin():
            session.add(LlmCall(run_id=self.run_id, purpose=record.purpose, model=record.model,
                                input_tokens=record.usage.input_tokens, output_tokens=record.usage.output_tokens,
                                image_count=record.usage.image_count, cost_micro_krw=record.cost_micro,
                                latency_ms=record.latency_ms, cache_hit=record.cache_hit, status=record.status))
```

## 예산 가드

`BudgetGuard(max_calls, max_tokens, allow)`는 실행 하나(검수 1회)마다 새로 만든다.

- 호출 전 `check(reserve_tokens=max_tokens)`: `calls >= max_calls`, `tokens + max_tokens > max_tokens 한도`, `allow()`가 `False`(또는 예외)면 HTTP 호출 없이 `budget_exceeded`.
- HTTP를 보낸 호출은 결과와 상관없이 `consume(usage)`로 호출 수 1, 토큰은 받은 `usage`만큼 늘린다(오류면 토큰 0). 캐시 적중은 세지 않는다.
- `allow`에는 월 예산 확인 같은 콜백을 넣는다. 호출마다 불리므로 가벼워야 한다.

## OpenRouter

```python
client = make_client(
    "https://openrouter.ai/api/v1",
    settings.llm_api_key,
    "anthropic/claude-haiku-5.5",
    app_url="https://parity.example",
    app_title="Parity",
    include_usage=True,
)
```

- `app_url`·`app_title`이 있으면 `HTTP-Referer`·`X-Title` 헤더를 보낸다. 비면 보내지 않는다.
- `include_usage=True`면 요청에 `usage={"include": true}`를 넣는다. 응답 `usage.cost`(달러)가 숫자면 `ChatResult.provider_cost`·`CallRecord.provider_cost`에 넣는다. `cost_micro`는 이와 별개로 `Pricing`으로 계산한다.
- 세 옵션 모두 기본 꺼짐이라 OpenAI 공식(`https://api.openai.com/v1`) 등 다른 OpenAI 호환 엔드포인트에는 아무 영향이 없다.
- 무료 모델은 분당·일 한도가 작고 업스트림 공용 풀 429가 잦다. `max_retries`·`backoff_max_s`를 작게 두고 `rate_limited:upstream`이면 판정 불가로 처리하는 편이 낫다.

## 생성자 인자

| 인자 | 기본값 | 의미 |
| --- | --- | --- |
| `base_url`, `api_key`, `model` | 필수 | 엔드포인트(`/chat/completions` 앞까지), Bearer 키, 기본 모델 |
| `timeout_s` | 60 | `httpx.Timeout` 초 |
| `max_retries` | 3 | 재시도 횟수(첫 시도 제외) |
| `backoff_base_s`, `backoff_max_s` | 0.5, 8 | 지수 백오프 시작값, 모든 대기의 상한 |
| `pricing` | `Pricing()` | 단가(기본 0) |
| `cache`, `recorder`, `budget` | 없음 | 훅 |
| `transport` | 없음 | 테스트용 `httpx.MockTransport` |
| `proxy` | 없음 | httpx 프록시 URL |
| `sleep` | `time.sleep` | 대기 함수 |
| `json_mode` | `True` | `False`면 처음부터 `response_format` 없이 보내고 응답에서 JSON을 잘라 읽는다 |
| `temperature` | 0 | |
| `app_url`, `app_title`, `include_usage` | 없음, 없음, `False` | OpenRouter 전용 |

`chat_json(..., model="...")`로 호출마다 모델을 바꿀 수 있다(판정류 모델 분리). 캐시 키에도 그 모델이 들어간다.

## 주의

- 동기 클라이언트다. 비동기 코드에서는 스레드로 넘겨 부른다.
- `max_tokens` 예약 방식이라 토큰 한도 근처에서는 실제로 쓸 토큰보다 일찍 막힐 수 있다.
- `response_format` 거부 판정은 오류 본문 문자열을 본다. 다른 문구로 거부하는 프로바이더는 `json_mode=False`로 쓴다.
- `invalid_json`도 토큰을 썼으므로 원가가 기록된다. 캐시에는 저장하지 않는다.

## 테스트

```bash
cd libs/llmclient
pip install -e '.[test]'
pytest -q
```

실제 프로바이더를 부르지 않는다(`httpx.MockTransport`, `sleep` 주입).
