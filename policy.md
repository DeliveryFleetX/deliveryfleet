# GitHub 협업 규칙

## 누가 어디를 수정할 수 있나요?

**내 담당 폴더와 `docs/`, `shared/`에서는 다른 사람의 승인 없이 직접 PR을 합칠 수 있어요.**
모든 변경은 PR(변경 사항을 합쳐 달라는 요청)을 거쳐요. `main`에 바로 올릴 수는 없어요.

| 팀원 | `turtlebot/` | `firmware/` | `rover/` | `voice-barista/` | `docs/` | `shared/` |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| WhatTheHJ | ✅ | ❌ | ❌ | ❌ | ✅ | ✅ |
| sonjunho96-03 | ❌ | ✅ | ❌ | ❌ | ✅ | ✅ |
| 3ShotCoffee | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ |
| snowflake-rider | ❌ | ❌ | ✅ | ✅ | ✅ | ✅ |

- ✅ 파일을 추가하거나 수정하거나 삭제할 수 있어요. 직접 PR을 열고 합칠 수 있어요.
- ❌ 다른 팀원의 담당 폴더예요. 바꿀 내용이 있으면 담당자에게 알려 주세요.

로버 코드는 비공개 저장소 [DeliveryFleetX/rover](https://github.com/DeliveryFleetX/rover)에 있어요. snowflake-rider만 수정할 수 있고, 다른 팀원은 읽을 수 있어요.

`docs/`, `shared/`, `README.md`는 팀원 누구나 자유롭게 바꿀 수 있어요. GitHub에 리뷰 요청이 떠도 승인을 기다릴 필요가 없어요.

## PR을 올리고 합치는 방법

1. 최신 `main`에서 작업용 브랜치를 만들어요. 예를 들어 문서를 고칠 때는 `docs/setup-guide`처럼 이름을 붙여요.
2. 파일을 수정하고 변경 내용을 저장한 뒤(커밋), 작업용 브랜치를 GitHub에 올려요(푸시).
3. GitHub에서 **Compare & pull request**를 누르고, 합칠 대상(`base`)이 `main`인지 확인해요.
4. 제목과 설명에 무엇을 왜 바꿨는지 적고 **Create pull request**를 눌러요.
5. **Files changed**에서 바꾼 파일을 확인해요. **Conversation**으로 돌아가 **Squash and merge** → **Confirm squash and merge**를 누르면 변경 내용이 한 번에 합쳐져요.

합친 뒤에는 GitHub가 작업용 브랜치를 자동으로 삭제해요.

## 저장소 관리자는 무슨 일을 하나요?

**snowflake-rider와 WhatTheHJ**가 저장소 관리자(`root-maintainers`)예요. 두 사람은 팀 전체에 영향을 주는 일을 함께 맡아요.

- 새 팀원을 추가하고, 팀원별 담당 폴더와 수정 권한을 관리해요.
- `main`을 보호하는 규칙과 PR을 합치는 규칙을 관리해요.
- 코드가 잘 빌드되는지, 테스트를 통과하는지 자동으로 확인하는 작업을 관리해요.
- 각자 만든 기능을 연결할 때 문제가 생기면 담당자들과 함께 해결해요.
- 배포할 버전을 정하고, 문제가 생기면 필요에 따라 변경 내용을 되돌려요.

## 설정 파일은 누가 바꿀 수 있나요?

아래 파일과 폴더는 관리자만 수정할 수 있어요. **다른 관리자의 승인 없이 직접 PR을 합칠 수 있어요.**

- `.github/`, `.claude/` 폴더 안의 파일
- 저장소 맨 위에 있는 `.gitignore`, `.gitattributes`, `.gitmodules`, `.editorconfig`

PR에는 어떤 설정을 왜 바꾸는지 적어요. GitHub에 리뷰 요청이 떠도 승인을 기다릴 필요가 없어요.

팀원 권한이나 브랜치 보호 규칙은 PR이 아니라 GitHub의 **Settings** 화면에서 바꿔요.

## GitHub가 자동으로 막아 주는 것은 무엇인가요?

| 규칙 | GitHub 설정 |
|---|---|
| `main`은 PR로만 바꿀 수 있어요 | 켜짐 |
| `main`을 삭제하거나 강제로 덮어쓸 수 없어요(force push) | 켜짐 |
| PR은 **Squash and merge**로만 합칠 수 있어요 | 켜짐 |
| 설정 파일은 관리자만 바꿀 수 있어요 | **꺼짐** |
| 담당 폴더는 담당자만 바꿀 수 있어요 | **꺼짐** |

- 담당 폴더와 설정 파일 규칙은 GitHub가 막아 주지 않아요. 합치기 전에 **Files changed**에서 다른 팀원의 폴더나 설정 파일이 섞이지 않았는지 직접 확인해 주세요.
