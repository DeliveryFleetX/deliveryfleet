# GitHub 협업 규칙

## 누가 어디를 수정할 수 있나요?

**내 담당 폴더와 `docs/`, `shared/`에서는 다른 사람의 승인 없이 직접 PR을 합칠 수 있어요.**
모든 변경은 PR(변경 사항을 합쳐 달라는 요청)을 거쳐요. `main`에 바로 올릴 수는 없어요.

| 팀원 | `turtlebot/` | `firmware/` | `rover/` | `kiosk-server/` | `docs/` | `shared/` |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| WhatTheHJ | ✅ | ❌ | ❌ | ❌ | ✅ | ✅ |
| sonjunho96-03 | ❌ | ✅ | ❌ | ❌ | ✅ | ✅ |
| 3ShotCoffee | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ |
| snowflake-rider | ❌ | ❌ | ✅ | ✅ | ✅ | ✅ |

- ✅ 파일을 추가하거나 수정하거나 삭제할 수 있어요. 직접 PR을 열고 합칠 수 있어요.
- ❌ 다른 팀원의 담당 폴더예요. 바꿀 내용이 있으면 담당자에게 알려 주세요.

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

## 설정 파일을 바꿀 때는 누가 승인하나요?

아래 파일과 폴더는 관리자만 수정할 수 있어요. **한 사람이 PR을 올리면 다른 한 사람이 내용을 확인하고 승인해요.**

- `.github/`, `.claude/` 폴더 안의 파일
- 저장소 맨 위에 있는 `.gitignore`, `.gitattributes`, `.gitmodules`, `.editorconfig`

| PR을 올린 사람 | 승인할 사람 |
|---|---|
| snowflake-rider | WhatTheHJ |
| WhatTheHJ | snowflake-rider |

1. PR을 올린 관리자가 어떤 설정을 왜 바꾸는지 적어요.
2. 다른 관리자가 **Files changed**에서 변경 내용을 확인해요. 문제가 없으면 **Review changes** → **Approve** → **Submit review**를 눌러요.
3. 승인이 끝나면 **두 관리자 중 누구나** **Squash and merge**로 PR을 합칠 수 있어요.

예를 들어 `docs/`의 문서만 고치면 바로 합칠 수 있어요. 같은 PR에 `.github/` 파일도 들어 있으면 관리자 승인이 필요해요.

GitHub의 **Settings** 화면에서 직접 바꾸는 팀원 권한이나 브랜치 보호 규칙에는 이 PR 승인 절차가 적용되지 않아요.

## GitHub가 자동으로 막아 주는 것은 무엇인가요?

| 규칙 | GitHub 설정 |
|---|---|
| `main`은 PR로만 바꿀 수 있어요 | 켜짐 |
| `main`을 삭제하거나 강제로 덮어쓸 수 없어요(force push) | 켜짐 |
| PR은 **Squash and merge**로만 합칠 수 있어요 | 켜짐 |
| 설정 파일을 바꾸는 PR은 관리자 한 명의 승인이 필요해요 | 켜짐 |
| 담당 폴더는 담당자만 바꿀 수 있어요 | **꺼짐** |

- 담당 폴더 규칙은 GitHub가 막아 주지 않아요. 합치기 전에 **Files changed**에서 다른 팀원의 폴더가 섞이지 않았는지 직접 확인해 주세요.
- 관리자는 PR에서 승인 규칙을 건너뛸 수 있는 권한이 있어요. 그래도 위의 승인 절차를 따라요.
