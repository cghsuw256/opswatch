# OpsWatch

Python 3.14 / Django 5.2.19. SQLite만 사용합니다. Docker에서는 구형·패치 사이트와 데이터베이스 초기화를 한 번에 실행합니다.

## 계정

- 유지보수 계정 `maint`의 초기 비밀번호는 구형(8000)에서 `maint123`, 패치(8001)에서 `maintmaint1234`입니다. 두 사이트는 각각 로그인합니다. 기존 DB의 기본 비밀번호는 시작 시 갱신되고, 패치 사이트에서 직접 바꾼 비밀번호는 유지됩니다.
- 명부 연동 계정 (구형·패치 공통, 초기 비밀번호는 모두 `opswatch123456`, 14자):

  | 이름 | 아이디 | 부서 | 호스트 진단 |
  | --- | --- | --- | --- |
  | 최하린 | `harin` | 상황실 | 불가 |
  | 이민준 | `minjun` | 체계운영 | 가능 |
  | 김서연 | `seoyeon` | 인력관리 | 불가 |

  로그인 후 이름·부서·계급은 해당 명부와 연결됩니다. 기존 `verify14` 테스트 계정은 시작 시 비활성화됩니다. 이전 초기 비밀번호를 그대로 쓰는 계정은 시작 시 새 초기 비밀번호로 갱신됩니다. 직접 바꾼 비밀번호는 유지합니다.

- 패치 로그인은 비밀번호 14자 이상을 검사하고, 실패 시 남은 시도 횟수를 표시합니다. IP별 매분 최대 5회 시도하며, 다음 분에 초기화됩니다.
- 새 데이터베이스에 `admin` 계정은 자동 생성되지 않습니다.

구형 사이트는 의도적으로 `auth_user.password`에 평문 비밀번호를 저장하고 입력값과 직접 비교합니다. 같은 행의 `account`는 로그인 아이디, `patched_password`는 패치 사이트용 해시입니다. 비밀번호 변경은 사이트별로 독립적입니다. 공유 DB를 읽을 수 있으면 구형 비밀번호가 노출되므로 실제 비밀번호를 사용하지 마세요.

기존 계정의 아이디·구형 평문·패치 해시는 마이그레이션으로 보존합니다. 원문을 모르는 해시에서는 평문을 복원할 수 없습니다. `password`가 비어 있는 계정은 구형 비밀번호를 별도로 설정해야 합니다. `seed_lab --keep-password`는 이미 설정된 구형 비밀번호를 유지합니다.

### 패치 사이트 계정 승인

구형 사이트에서 `auth_user`에 직접 추가한 계정은 패치 사이트(8001)에 로그인할 수 없습니다. 패치 로그인과 세션 복원은 `inventory_patchedaccount`에 승인된 계정만 허용하며, 관리자·슈퍼유저도 예외가 없습니다. 초기 계정 `maint`, `harin`, `minjun`, `seoyeon`은 시작 시 승인됩니다. 추가 정상 계정은 `create_operator` 명령으로 생성하세요. 기존에 다른 방식으로 만든 계정은 자동 승인하지 않습니다.

승인 목록은 동일한 DB에 있으므로 구형 컨테이너 셸에서 이 목록까지 변조하는 공격을 막지는 못합니다. 완전한 격리가 필요하면 패치 사이트의 컨테이너·DB·비밀키·접근 권한을 분리해야 합니다.

## Docker 실행 (권장)

Windows는 Docker Desktop의 Linux 컨테이너 모드, Linux는 Docker Engine과 Compose 플러그인이 필요합니다. 호스트에 Python이나 `ping`을 설치할 필요는 없습니다.

```sh
docker compose up --build -d --wait
```

구형 사이트는 http://127.0.0.1:8000/login/, 패치 사이트는 http://127.0.0.1:8001/login/ 에서 열립니다. 두 포트는 호스트의 `127.0.0.1`에만 공개됩니다.

시작 시 두 설정의 마이그레이션과 실습 데이터 생성을 순서대로 실행합니다. 두 사이트는 Docker 볼륨 `opswatch-data`의 `/data/db.sqlite3`를 공유합니다. 기존 로컬 `db.sqlite3`는 자동 복사하지 않습니다. 재시작하거나 이미지를 다시 만들어도 볼륨의 데이터와 변경한 비밀번호는 유지됩니다.

```sh
docker compose ps
docker compose logs -f
docker compose down
```

데이터까지 완전히 초기화하려면 `docker compose down --volumes` 후 다시 시작합니다. 이 명령은 Docker 볼륨의 실습 데이터를 삭제합니다.

컨테이너 셸과 추가 운영 계정 생성:

```sh
docker compose exec opswatch sh
docker compose exec opswatch python manage.py create_operator operator --name 운영자 --rank 중사 --diagnostics
```

### Docker 검증

```sh
docker compose exec opswatch python manage.py test --settings=config.settings
docker compose exec opswatch python manage.py test --settings=config.patched
```

호스트에 Python이 있으면 `python docker/smoke_test.py`로 두 포트의 로그인, 정적 파일, 실제 셸 진단을 확인할 수 있습니다. GitHub Actions에서도 이미지 빌드·두 사이트 접속·회귀 테스트·컨테이너 교체 후 데이터 보존을 검사합니다.

## Python으로 직접 실행 (Docker 없이)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver
```

`python manage.py runserver`는 구형 `8000`과 패치 `8001`을 함께 실행합니다. 데이터는 `db.sqlite3` 하나에 있습니다.

## 테스트 URL

- 구형 로그인: http://127.0.0.1:8000/login/
- 구형 당직 연락망: http://127.0.0.1:8000/staff/
- 구형 호스트 진단: http://127.0.0.1:8000/admin/diagnostics/
- 패치 로그인: http://127.0.0.1:8001/login/
- 패치 호스트 진단: http://127.0.0.1:8001/admin/diagnostics/

### 호스트 진단 탭에서 명령 실행

구형 사이트에 `maint` 계정으로 로그인한 뒤 **호스트 진단** 탭에서 다음 값을 진단 대상으로 입력합니다.

```text
127.0.0.1;echo ok
```

구형 진단 뷰는 입력값을 검사하지 않고 `ping -c 3` 뒤에 붙입니다. 위 예시는 ping 결과 뒤에 `ok`를 출력합니다. Docker에서는 `OPSWATCH_NATIVE_SHELL=1`로 실제 `/bin/sh`를 실행하며, 명령은 컨테이너 내부에서 실행됩니다.

### SQLite 인원 데이터 실습

최초 마이그레이션에서 `unit_members.csv`의 데이터를 `members` 테이블에 넣습니다. 열 이름은 CSV와 동일한 `계급`, `이름`, `전화번호`, `주소`, `이메일주소`입니다. Docker DB 경로는 `/data/db.sqlite3`이며 컨테이너에 `sqlite3` CLI가 포함됩니다. 기존 볼륨에도 다음 시작 시 테이블이 추가되며, 이후 SQL로 수정한 데이터는 재시작해도 유지됩니다. 이 테이블은 실습용이며 웹 인원 조회·당직 연락망과는 별개입니다.

컨테이너 셸에서 `sqlite3 /data/db.sqlite3`를 한 번 실행해 대화형으로 접속한 뒤 짧은 SQL을 입력할 수 있습니다.

```text
sqlite3 /data/db.sqlite3
SELECT * FROM members;
UPDATE members SET 전화번호='010-0000-0000' WHERE 이름='한서윤';
.quit
```

구형 호스트 진단도 같은 사용자 권한으로 이 DB를 조회·수정할 수 있습니다. 패치 사이트에서는 셸 명령을 실행하지 않습니다.

### 두 값으로 실습 계정 추가

SQLite에서 다음 한 줄로 구형 로그인 계정을 추가합니다. 나머지 필수 컬럼은 DB 기본값으로 채워지며 관리자 권한은 부여되지 않습니다.

```sql
INSERT INTO auth_user (account, password) VALUES ('demo', 'demo1234');
```

구형 사이트에서 `demo` / `demo1234`로 로그인할 수 있습니다. 패치 사이트에는 승인되지 않으며 패치용 비밀번호도 설정되지 않습니다.

Python 직접 실행은 기존 호환 동작을 유지합니다. `;`로 나뉜 명령을 처리하고, `echo`는 인수를 공백으로 이어 줄바꿈과 함께 출력하며, `cat`은 파이썬이 파일을 읽어 화면에 붙입니다. Windows에서도 Git, WSL, 별도 `sh` 없이 위 `echo` 예시를 실행할 수 있습니다. Docker가 설치되지 않은 환경에서는 이 방식으로 실행할 수 있습니다.

패치 사이트는 명령을 실행하지 않고 등록 호스트의 저장된 점검 기록만 조회합니다. 구형 사이트는 의도적으로 취약한 로컬 실습용입니다. Docker 포트를 외부에 공개하거나 Docker 소켓·호스트 디렉터리를 연결하지 마세요.

### 같은 내부망에서 패치 사이트 열기

`ipconfig`에서 이 PC의 Wi-Fi 또는 이더넷 IPv4 주소를 확인한 뒤 실행하세요.

```powershell
python manage.py runserver --lan 192.168.25.55
```

주소는 실제 IPv4로 바꾸고, 다른 기기에서 `http://<IPv4>:8001/`을 엽니다. 레거시 사이트는 이 PC의 `127.0.0.1`에만 열립니다. 신뢰하는 내부망에서 테스트 계정만 사용하고 공유기 포트포워딩은 하지 마세요. Windows 방화벽에서 막히면 개인 네트워크의 로컬 서브넷에만 TCP `8001`을 허용하세요.


## 영관급 가상 인물

소령·중령·대령을 각 2명씩 총 6명 추가합니다. 마이그레이션으로 인원 조회와 당직 연락망 DB에 함께 등록하므로 기존 Docker 볼륨에도 다음 시작 시 반영됩니다. 이 인물들은 로그인할 수 없는 전시용 데이터이며, 연락처는 가상 값입니다.
