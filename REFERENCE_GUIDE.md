# Reference guide — Industrial SF horror map

2026-12-27 조사 기준. 아래는 실제 제작자 포트폴리오 및 공식 자료를 바탕으로 추출한 방향이다. 원본 이미지 파일의 출처와 해상도는 references/manifest.json에 기록한다. 이미지는 시각 연구용이며 상업용 게임 텍스처·메시로 재사용하지 않는다. 원작의 정확한 내부 수치가 아닌 제작 지침이다.

## Dead Space remake
- Xavier Perreault (Lead Environment Art): [Process](https://xperreault.artstation.com/projects/rJlb8O) — 모듈러 아키텍처, 마스터 셰이더, 월드 마스킹, 테마, 제작 단계.
- [Tram Control](https://xperreault.artstation.com/projects/kQNVKx) — 제어실 구성과 최종 폴리싱.
- [Vistas](https://xperreault.artstation.com/projects/Ke3XQo) — 대규모 선체 실루엣, 원근과 구도.
- [Corruption](https://xperreault.artstation.com/projects/Evzrmv) — 유기체 침식과 재질 변화.
- [Philippe Pelletier — Art Blast](https://pelletier3d.com/projects/elPV8G) — 실제 레벨의 모듈러 구조·UV·셰이더·소품·오염·데칼.
- [AMC Studio — Trims](https://amcrostudio.artstation.com/projects/Alk6re) — 트림 시트, 타일링 재질, 키트배싱.
- [Liquid Development — Dead Space](https://www.liquiddevelopment.com/portfolio/dead-space) — 월드빌딩 및 산업 설비.
- [Joel Zakrisson — Environments](https://joelzakrisson.com/deadspace_environments.html) — 환경 마감과 오염.
- [Motive 공식 환경 아트 딥다이브](https://www.youtube.com/watch?v=OwnPa_soDvw), [라이팅](https://www.youtube.com/watch?v=Ywv7Jg7Luw8), [VFX](https://www.youtube.com/watch?v=UyKHwhlkplU)

## The Callisto Protocol
- [Sam Juarez — Power Station](https://samj.artstation.com/projects/eJO4OJ) — 거대한 기계, 장비와 공간 배치.
- [Cargo: Maintenance](https://samj.artstation.com/projects/eJOz5J) — 어두운 정비 구역과 하드서피스/유기체 실루엣.
- [Habitat: Dome](https://samj.artstation.com/projects/lRJynG) — 플랫폼과 파손.
- [Yan Ostretsov — Technical Lighting](https://yan.artstation.com/projects/yJ1J9J) — 영화적 색보정, 필름스톡 기반 LUT, 그레인, 동적 조명.
- [Brittany Graham — Power Reactor](https://bzzybee.artstation.com/projects/NGn6xJ) — 차단기·케이블, 환경 마감.
- [Meridiem Games — The Callisto Protocol](https://meridiem-games.com/en/game/the-callisto-protocol) — 게임 스크린샷.
- [Steam: Dead Space](https://store.steampowered.com/app/1693980/Dead_Space/), [Steam: The Callisto Protocol](https://store.steampowered.com/app/1544020/The_Callisto_Protocol/) — 공식 배포 스크린샷.

## 분석 관점
1. 구조: 복도의 단면이 입체적인가? 지지구조와 설비가 설득력 있는가?
2. 레벨: 좁은 정비 구역과 거대한 랜드마크, 다층 구조와 기능별 공간 대비.
3. 재질: 금속/콘크리트/고무/유리의 거칠기, 접촉 마모, 누수, 도장, 결합부.
4. 라이팅: 동기화된 실제 광원과 역광, 그림자·반사·포그, 시선 유도.
5. 스토리: 시설이 정상적으로 작동하던 흔적과 사고 이후 국소적 상태 변화.
6. 모델링: 대/중/소 디테일 위계, 모듈 재사용과 고유 히어로 에셋 균형.
7. 제작: 레퍼런스를 읽은 후 독자적인 설계를 구축하고 실제 카메라에서 반복 검증.

## 모델 기준
[Anthropic — Introducing Claude Opus 5.6 and Sonnet 5.6](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6) — 공식 발표. 장기 에이전트 작업, 공간 이해 및 코딩 역량을 활용하는 목표 중심 프롬프트로 설계했으며 상용급 결과를 자동 보장하지는 않는다.


## 로컬 이미지 우선순위 및 읽는 순서
- dead_space/004: 제어실·산업 설비의 밀도, 조명과 기능적 구조.
- dead_space/002, 019: 다층 산업 통로, 난간·보강 프레임·깊이감과 규모.
- dead_space/006, 008, 009: 전기·화재·비상조명 등 상태 변화.
- dead_space/011, 032: 유기체 침식과 기존 건축의 대비.
- dead_space/020: Joel Boucquemont의 Dead Space 2 산업 복도 컨셉(리메이크 스크린샷과 구분).
- callisto/021, 043: 다층 감옥 구조, 반복 프레임과 난간, 수직 규모감.
- callisto/022, 044: 기능적 경고 표지·격벽·바닥 마모·좁은 통로. 044는 Leeda의 컨셉 아트로 표시된 재게시 자료이며 원작의 실제 실시간 화면은 아니다.
- callisto/035, 038: 습기, 오염, 동굴과 인공 구조의 대비.
- real_industrial/048: 실제 선박 기관실의 고밀도 배관, 연결부, 설비의 기능적 구성.
- real_industrial/049, 050: 실제 제약 제조시설의 청결한 재질, 파이프와 정밀설비, 산업적 규모.
- [Lee Souder — Prison](https://www.behance.net/gallery/161793429/The-Callisto-Protocol-Prison): Grasshopper로 기본 구조를 만들고 ZBrush로 기계 디테일을 추가한 제작자 설명. 043은 해당 컨셉의 재게시본이다.

카테고리별 contact_sheet_*.jpg로 빠르게 개요를 보고, 실제 작업에서는 반드시 원본 파일을 확대해 재질과 형태를 관찰한다. Steam 이미지 중 캐릭터가 포함된 장면은 플레이 카메라 기준의 공간 스케일 및 라이팅 확인에 사용한다.

## 확보 상태
일부 ArtStation 페이지의 Windows 직접 요청은 HTTP 403으로 차단되었다. 해당 제작자 자료는 링크로 남겼으며 접근 가능한 원본 포트폴리오와 공식 스크린샷으로 보완했다. 모든 이전 조사 이미지의 완전한 복제본을 확보한 것은 아니다. 최종 로컬 이미지 28장(Dead Space 17, Callisto 8, 실제 산업 시설 3)을 시각적으로 검토하고 해상도 중복 및 캐릭터 중심 이미지를 제외했다. 파일의 정확한 출처 URL과 해상도·SHA-256 및 일부 다운로드 실패는 manifest.json에 기록했다.

