# PRD — 글로벌 뷰티 숏폼 기획 에이전트

**Version:** 1.0
**Date:** 2026-02-21
**Owner:** Beauty Creator (Solo)

---

## 1. 프로젝트 목표

뷰티 브랜드 협찬 유치를 위한 숏폼 콘텐츠를 **데이터 기반**으로 자동 기획.
YouTube Shorts 상위 영상을 벤치마킹하여 → 영어 Voiceover 대본 + 촬영 기획서를 **HTML로 출력**.

### 성공 기준
- [ ] YouTube Shorts 최근 90일 / 조회수 TOP 3 자동 수집
- [ ] 각 영상의 썸네일(이미지) + 임베드 플레이어(오디오) + 자막 추출
- [ ] 스타일 가이드 기반 영어 대본 자동 생성 (컷별 [Visual / Audio / Edit] 형식)
- [ ] 브라우저 대시보드에서 벤치마크 3개 + 기획안 한 화면에 확인 가능
- [ ] [Download HTML] 버튼으로 기획서 오프라인 보관 가능

---

## 2. 기술 아키텍처

```
[사용자 입력: 아이디어]
        ↓
[YouTube Shorts 검색 — yt-dlp]
        ↓
[필터: 최근 90일 + 조회수 정렬]
        ↓
[데이터 추출: 썸네일 URL / embed URL / 자막]
        ↓
[Writer Agent: 대본 생성]
        ↓
[Flask 대시보드 렌더링]
        ↓
[HTML 다운로드]
```

---

## 3. 필수 필터 조건 (엄격 준수)

| 항목 | 조건 |
|---|---|
| 기간 | 현재 날짜 기준 **최근 90일(3개월) 이내** 업로드 |
| 정렬 | 관련도(relevance) ❌ → **조회수(viewCount) 내림차순** ✅ |
| 결과 수 | 상위 **3개** |
| 카테고리 | Beauty / Skincare / K-beauty 관련 Shorts |

---

## 4. 추출 항목

| 데이터 | 수집 방법 |
|---|---|
| 썸네일 URL | yt-dlp `thumbnail` 필드 |
| 오디오 소스 | YouTube embed iframe (플레이어 포함) |
| 자막(Transcript) | youtube-transcript-api (영어 우선, 자동생성 fallback) |
| 조회수 | yt-dlp `view_count` 필드 |
| 업로드 날짜 | yt-dlp `upload_date` 필드 (필터 기준) |
| 채널명 | yt-dlp `channel` 필드 |
| 영상 길이 | yt-dlp `duration` 필드 |

---

## 5. 대시보드 레이아웃 (app.py)

```
┌─────────────────────────────────────────┐
│  ✨ GLOW PLAN — Beauty Shorts Planner   │
├─────────────────────────────────────────┤
│  [아이디어 입력창]           [Analyze]  │
├──────────┬──────────┬───────────────────┤
│ VIDEO 1  │ VIDEO 2  │ VIDEO 3           │
│ embed    │ embed    │ embed             │
│ analysis │ analysis │ analysis          │
├──────────┴──────────┴───────────────────┤
│  📝 CONTENT BRIEF (Writer 기획안)       │
│  Hook / Script Cuts / Shooting Notes    │
│                    [Download HTML] ↓    │
└─────────────────────────────────────────┘
```

---

## 6. Writer 출력 형식

각 대본은 반드시 아래 형식을 따라야 한다:

```
**CUT 1 — HOOK | 0:00–0:03**
[Visual: 화면 설명]
[Audio: "영어 대사"]
[Edit: 편집 지시 (비트 전환, 슬로모, 텍스트 등)]
```

---

## 7. 기술 스택

| 레이어 | 기술 |
|---|---|
| YouTube 데이터 수집 | `yt-dlp` |
| 자막 추출 | `youtube-transcript-api` |
| 웹 서버 | `Flask` |
| 프론트엔드 | Vanilla HTML/CSS/JS (의존성 최소화) |
| 폰트 | Google Fonts CDN (Playfair Display, Inter) |

---

## 8. 비기능 요구사항

- `.env` 파일에 API 키 보관 — 절대 git 커밋 금지
- 검색 실패 시 에러 메시지 + 재시도 안내
- 로딩 중 스피너/상태 표시 (YouTube 응답 5~30초 소요 가능)
- 다운로드 HTML은 외부 의존성 없이 오프라인 열람 가능

---

## 9. 향후 확장 (V2)

- Notion API 연동 → 기획안 자동 발행
- 복수 기획안 배치 생성 (--count N)
- 스케줄러 → 매주 자동 트렌드 리포트
