# deliveryfleet

## 누가 어디를 수정할 수 있나요?

**내 담당 폴더와 `docs/`, `shared/`에서는 다른 사람의 승인 없이 직접 PR을 합칠 수 있어요.**
모든 변경은 PR(변경 사항을 합쳐 달라는 요청)을 거쳐요. `main`에 바로 올릴 수는 없어요.

| 팀원 | `turtlebot/` | `firmware/` | `rover/` | `kiosk-server/` | `docs/` | `shared/` |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| WhatTheHJ | ✅ | ❌ | ❌ | ❌ | ✅ | ✅ |
| sonjunho96-03 | ❌ | ✅ | ❌ | ❌ | ✅ | ✅ |
| 3ShotCoffee | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ |
| snowflake-rider | ❌ | ❌ | ❌ | ✅ | ✅ | ✅ |

- ✅ 파일을 추가하거나 수정하거나 삭제할 수 있어요. 직접 PR을 열고 합칠 수 있어요.
- ❌ 다른 팀원의 담당 폴더예요. 바꿀 내용이 있으면 담당자에게 알려 주세요.

`docs/`, `shared/`, 이 `README.md`는 팀원 누구나 자유롭게 바꿀 수 있어요. GitHub에 리뷰 요청이 떠도 승인을 기다릴 필요가 없어요.

## PR을 올리고 합치는 방법

1. 최신 `main`에서 작업용 브랜치를 만들어요. 예를 들어 문서를 고칠 때는 `docs/setup-guide`처럼 이름을 붙여요.
2. 파일을 수정하고 변경 내용을 저장한 뒤(커밋), 작업용 브랜치를 GitHub에 올려요(푸시).
3. GitHub에서 **Compare & pull request**를 누르고, 합칠 대상(`base`)이 `main`인지 확인해요.
4. 제목과 설명에 무엇을 왜 바꿨는지 적고 **Create pull request**를 눌러요.
5. **Files changed**에서 바꾼 파일을 확인해요. **Conversation**으로 돌아가 **Squash and merge** → **Confirm squash and merge**를 누르면 변경 내용이 한 번에 합쳐져요.

합친 뒤에는 GitHub가 작업용 브랜치를 자동으로 삭제해요.

## 저장소 설정을 바꿀 때

아래 항목은 저장소 관리자만 수정할 수 있어요. PR을 합치려면 **다른 관리자 한 명의 승인**이 필요해요.

- `.github/`, `.claude/` 폴더
- 저장소 최상위에 있는 `.gitignore`, `.gitattributes`, `.gitmodules`, `.editorconfig`
