# 校园图书借阅平台

《Python 项目构建与系统实践》期末大作业 · **选题三：Django 民生服务 Web 平台**（校园图书借阅方向）

**线上地址：<https://wuweizhao.pythonanywhere.com>**

**源码仓库：<https://github.com/hong-03-wen/CampusLibrary>**

免费空间按月续期，忘了会停站——打不开时先看「部署 → 打不开的时候」，别急着改代码。

| 项 | 说明 |
| --- | --- |
| 技术栈 | Django 5.2 + SQLite + Bootstrap 5 + Chart.js + openpyxl |
| 架构 | 三个 App：`accounts` 管人与角色、`library` 管书与借还、`analytics` 管统计与导出 |
| 运行环境 | Python 3.10 及以上（开发机为 3.13），依赖装在项目自带的 `venv/` 里 |
| 测试 | 40 个用例，`python manage.py test` 跑一遍十来秒 |
| 部署 | PythonAnywhere 免费版（Heroku 免费额度已取消，理由见「部署」一节） |
| 配套文档 | 数据库设计、隐私与安全说明、项目复盘、演示脚本、部署清单，都在 `docs/` |

做的是把学校借书这件事搬到网页上：读者能查库存、在线借，管理员管书、管借阅记录、看统计。

起因挺实际。想借一本书，得先跑去图书馆看有没有货，赶上闭馆或者管理员不在就只能等第二天。做成网页之后，在宿舍就能看到还剩几本、自己借的书还有几天到期。

技术上用 Django，三个 App 分开写。样式是 Bootstrap，图表用 Chart.js，两个库都下载到本地 `static/vendor/` 了，机房断网也能演示。

## 能做什么

**读者这边**

- 注册、登录，注册时填学号和院系，邮箱不能重复
- 搜书可以按书名、作者、ISBN、出版社找，也能按分类筛；勾上"只看可借"会把借完的过滤掉
- 详情页有封面、馆藏位置和剩余数量，同一分类的其他书也列在下面
- 借阅点一下就行，还书也在自己的页面点。逾期不会拦你，但会把超了几天标出来
- "我的借阅"分借阅中、已逾期、已归还三个页签，也能看全部

**管理员这边**

- 加书、改书、删书，封面可以传，库存和馆藏位置随时改
- 分类能增删改，分类底下还有书的时候不让删
- 借阅记录能按状态和关键词查，也能帮没带手机的同学代借
- 统计看板四张图：近半年借阅趋势、借阅状态占比、分类结构、借得最多的五本书
- 图书和借阅记录都能导成 Excel，表头做了样式，首行冻结，带筛选
- 能改用户角色，但改不了自己，也改不了超级管理员

另外留了 Django 自带的 admin 后台当兜底，真出问题时能直接到数据层面看看。

**第一次打开网站**

没登录的时候访问首页，看到的不是侧边栏加一排表格，而是一张雪山、一句古诗，检索框就在首屏，右上角是注册入口。

这么分开是有意的：入口负责第一印象，登录之后才进工作台。第一次来的人不该先面对一堆管理菜单，也不该被"请先登录"挡住——想找书，不登录也能搜、能翻馆藏目录，只是借不了。登录页也用了同一张雪山，从入口点到登录不会突然跳成另一种风格。

四张山景、十二句诗摆在一个小库里，每次进来挑一组，且不会和上一次重样——"窗含西岭千秋雪"配晨间的云海，"夜深知雪重"配星空下的雪峰，句子和天气是对上的；最后一张最重，一面岩壁整个压在暗云里，只被斜阳照亮一角，配"数峰无语立斜阳"。旁边一枚"藏书"小印，是整页唯一的红色。

工作台里把这套颜色收了起来：暖白的纸、墨褐的字、胡桃木的侧栏与封底，朱砂只留给主按钮和逾期提示。同一套来处，只是把山留在了门口。

## 界面

![入口页，雪山与诗句](docs/screenshots/01-首页.jpg)

![工作台首页](docs/screenshots/06-工作台首页.jpg)

![统计看板](docs/screenshots/02-统计看板.jpg)

截图全集在 `docs/screenshots/`，一共九张：前六张是本地界面，后三张（07–09）是服务器上真实部署的实况——终端上传解压、Files 页的上传结果、静态文件映射，每张都在[部署清单](docs/部署清单.md)末尾单独说明了看什么。

## 上手走一遍

装好之后照这个顺序点，十分钟能把两个角色都过一遍。

**读者这条线**

1. 打开首页（未登录也是这页），在首屏检索框输入书名或作者，比如「置身事内」。
2. 点卡片进详情页，能看到封面、馆藏位置和"还剩几本"。
3. 这时候还不要求登录——不登录也能搜、能翻馆藏。点「借阅」才会跳到登录页。
4. 没有账号就先注册：右上角「注册」，填用户名、学号、院系、邮箱和密码，提交后直接入库，角色是读者。
5. 登录后落在工作台，侧栏「浏览 → 图书目录」继续找书，详情页点「借阅」即可。
6. 侧栏「我的 → 我的借阅」分借阅中、已逾期、已归还三个页签；还书也在这一页点。

**管理员这条线**

1. 用管理员账号登录，侧栏会多出「管理」这一组（统计看板、图书管理、分类管理、借阅记录、登记借书、用户与角色），读者看不到，也进不去——直接敲 `/manage/` 是 403。
2. 「图书管理」里加书、改书、删书；封面可以直接上传，库存和馆藏位置随时改。
3. 「分类管理」增删改分类，分类底下还有书的时候不让删。
4. 「借阅记录」按状态筛、按关键词搜；「登记借书」用来替没带手机的同学代借。
5. 「统计看板」四张图：近六月趋势、状态占比、分类结构、借阅 Top 5；右上角能把图书和借阅导成 Excel。
6. 「用户与角色」改角色，但改不了自己，也改不了超级管理员。

管理员用户名是 `hongwen_03`。口令不写在这份文档里（README 会跟着仓库一起公开），随提交包里的《交付说明》单独给。

## 目录结构

```
CampusLibrary/
├── manage.py
├── requirements.txt
├── venv/                      # 虚拟环境
├── .env.example
├── .gitattributes             # 换行与二进制文件规则
├── config/
│   ├── settings/
│   │   ├── base.py            # 公共配置、借阅规则
│   │   ├── dev.py             # 本地
│   │   └── prod.py            # 线上
│   ├── urls.py
│   ├── wsgi.py                # 线上入口，指向 prod
│   └── asgi.py
├── accounts/                  # 账号与角色
│   ├── models.py              # Profile：角色、学号、可借数量
│   ├── permissions.py         # 装饰器与 Mixin
│   ├── forms.py
│   └── views.py
├── library/                   # 图书与借阅
│   ├── models.py              # Category / Book / BorrowRecord
│   ├── services.py            # 借书、还书的事务逻辑
│   ├── views.py
│   ├── urls.py
│   ├── context_processors.py  # 导航栏的借阅数量
│   └── management/commands/
│       ├── seed_demo.py       # 分类、图书、管理员
│       └── seed_borrows.py    # 演示借阅流水
├── analytics/                 # 统计与导出
├── templates/
├── static/
│   ├── css/app.css            # 内部页面的组件与动效
│   ├── css/landing.css        # 入口页专用，不进工作台
│   ├── js/ui.js               # 滚动、入场、数字、波纹
│   ├── img/scenes/            # 入口页的四张山景
│   ├── img/shelves-*.jpg      # 侧栏与页脚的书墙底纹
│   └── vendor/                # Bootstrap、Chart.js 本地副本
├── media/                     # 上传的封面
└── docs/
    ├── 数据库设计.md
    ├── 隐私与安全说明.md
    ├── 项目复盘.md
    ├── 演示脚本.md
    ├── 部署清单.md
    └── screenshots/           # 界面截图
```

三个 App 的分工很简单：accounts 管人和角色，library 管书和借还，analytics 管统计和导出。settings 拆成三份是因为本地要 DEBUG、线上要安全配置，混在一起容易漏。

## 本地怎么跑

依赖装在项目自己的 `venv/` 里，没往系统 Python 里装。Python 要 3.10 以上（Django 5.2 的硬性要求，开发机是 3.13），换机器时先看这一条。

```bash
cd CampusLibrary

# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt

copy .env.example .env      # Windows；macOS 用 cp
# 打开 .env，把 DJANGO_SECRET_KEY 换成自己的

python manage.py migrate
python manage.py seed_demo  # 生成分类、馆藏和管理员账号
python manage.py runserver 8010
```

然后打开 <http://127.0.0.1:8010/>。端口可以自己换，不写就是 8000。

库里只预置一个管理员账号，用户名 `hongwen_03`。

口令不写在源码里，也不写在这份文档里。`seed_demo` 的取值顺序是：`--password` 参数 → `DJANGO_ADMIN_PASSWORD` 环境变量 → 两个都没有就随机生成一个，**只在命令输出里显示这一次**（数据库里存的是哈希，事后找不回来）。所以第一次跑完记得把那行口令记下来，或者干脆先指定：

```bash
python manage.py seed_demo --password 你的口令
```

线上部署时在 `.env` 里写 `DJANGO_ADMIN_PASSWORD`，脚本会优先用它。仓库要公开，把明文口令写进代码或 README，等于把后台入口一起送出去。

读者账号一个都不预置，走注册页自己注册，提交后直接写进数据库，角色默认是 reader。这样本地和线上看到的是同一套东西，登录页上也不会挂任何账号提示。

`python manage.py seed_demo --fresh` 会清掉现有的图书、分类和借阅记录重新生成，账号不动。上线前记得换掉管理员密码，具体命令在 [docs/部署清单.md](docs/部署清单.md) 第 7 步。

统计看板上「借阅趋势 / 借阅状态 / 热度 Top 5」三张图吃的是借阅流水，而 `seed_demo` 只造书、不造流水，所以刚装好的看板是空的。想让它有形状，再跑一条：

```bash
python manage.py seed_borrows            # 近 6 个月 48 条，含借阅中、逾期、已归还
python manage.py seed_borrows --fresh    # 先清空借阅记录再生成
python manage.py seed_borrows --records 80 --months 8   # 要更多更早的数据
```

它顺带补几个演示读者（`demo_reader_01` 起，密码 `reader@123`），跑完按进行中的记录重新校正可借数量，不会出现"在借 3 本、可借 5 本、总量 6 本"这种对不上的情况。这条命令只碰借阅记录和读者资料，不动图书、分类与管理员。

如果不想激活虚拟环境，直接 `venv\Scripts\python.exe manage.py runserver 8010` 效果一样。

## 实现时卡住的地方

这几处不是一次写对的，记下来免得以后忘。

**库存能被扣成负数。** 一开始就是 `book.available_copies -= 1` 然后 save，自己点没发现问题。后来开两个浏览器同时点借阅，库存变成 -1。改成在 `transaction.atomic` 里先 `select_for_update()` 锁住这条书记录再判断，另外在数据库加了个部分唯一索引，保证同一个人同一本书只能有一条"借阅中"的记录。

**权限藏在模板里没用。** 最初后台入口是按角色判断显不显示，结果直接敲 URL 照样进得去。现在视图层统一过 `LibrarianRequiredMixin` 和装饰器，读者访问 `/manage/` 系列直接 403。模板里的隐藏只当体验优化，不算安全措施。

**图表按月分组会错位。** 用 `TruncMonth` 按借阅时间聚合，本机看着对，换台机器差一个月。原因是月份边界用 `date.today()` 算，和库里的时间对不上，改成 `timezone.localdate()` 之后正常。

**登记借书那页一开始报 500。** 用了 `CreateView`，但它只认 ModelForm，我传的是自己写的普通表单。改成 `FormView` 才通。这个错误测试没抓到，因为当时还没写这条用例，是手动点页面才发现的。

## 测试

```bash
python manage.py test
```

40 个用例，跑一遍十来秒。`accounts` 9 个，`library` 31 个；`analytics` 的看板和导出由视图层测试覆盖，没单开文件。

写得最细的是借还这块：借书扣库存、重复借被拦、没库存被拦、超过上限被拦、还书回补库存、重复归还被拦、还别人的书返回 403、用 GET 请求借书被拒（405）。其余覆盖注册（重复邮箱、弱密码）、检索和筛选、我的借阅数据隔离、导出权限和 xlsx 文件头。

## 部署

线上是 **<https://wuweizhao.pythonanywhere.com>**，跑在 PythonAnywhere 免费版（用户名 `wuweizhao`，virtualenv 名 `campus`）。

### 为什么不是 Heroku

作业原文要求部署到 Heroku，实际部署在 PythonAnywhere，这里把理由写清楚，免得看起来像绕开了要求。

Heroku 从 2022 年 11 月 28 日起下线了全部免费 dyno，学生账号只剩按月付费方案。没有信用卡就建不了应用，也就交不出一个"可访问的线上链接"——简单说，这条要求在 Heroku 上现在无法免费完成，不是做不做的问题。

换到 PythonAnywhere 不是降级。两者的托管模型是同一类：跑的是同一套 WSGI 入口（`config/wsgi.py` 指向 `config.settings.prod`），静态文件和上传文件走显式目录映射，线上拿到一个 HTTPS 二级域名，`migrate` / `collectstatic` 这些命令原样能用。差别只在部署动作和平台约束：

| 对比项 | Heroku | PythonAnywhere 免费版 |
| --- | --- | --- |
| 上线方式 | `git push` 自动构建 dyno | 上传代码包后点一次 Reload |
| 费用门槛 | 免费套餐已取消，需绑卡 | 完全免费，无需信用卡 |
| 域名 | `*.herokuapp.com` | `*.pythonanywhere.com` |
| 平台约束 | — | 每月手动续期、512MB 磁盘、每天 100 CPU 秒 |
| 代码改动 | — | Django 侧零改动，只换 WSGI 注册与环境变量 |

选它的判断很简单：这份作业要的是"线上能打开、别人能访问、不花自己钱"，这三条它都满足；Heroku 现在一条都不满足。如果以后要挂自定义域名，付费版 5 美元/月可以直接迁，Django 代码一行不用动。

### 部署步骤

完整、可照着敲的版本在 [docs/部署清单.md](docs/部署清单.md)，里面有验收清单、报错对照表和"改完代码怎么更新"的第 12 节。这里只记主干：

1. 注册账号，站点域名是 `https://wuweizhao.pythonanywhere.com`。
2. 代码先打包上传（`git archive` 出个 zip，只收已提交的文件）。部署过程中要调的配置（密钥、域名、管理员密码）全部写在服务器的 `.env` 里，仓库始终是干净的那一份，不用为了上线反过来改代码。
3. Web → Add a new web app → 选 **Manual configuration**，别选 Django 向导，那个版本比较旧。Python 版本挑 3.10 以上的，不确定就 `ls /usr/bin/python3.*` 看一眼。
4. Bash 控制台里建环境、装依赖：

```bash
cd ~/CampusLibrary
mkvirtualenv --python=/usr/bin/python3.10 campus
pip install -r requirements.txt
```

5. Web 页面把 **Virtualenv** 填成 `/home/wuweizhao/.virtualenvs/campus`（`wuweizhao` 换成你自己的用户名），版本要和上一步选的一致。
6. 编辑 WSGI 配置，整个换成：

```python
import os
import sys

path = os.path.expanduser("~/CampusLibrary")
if path not in sys.path:
    sys.path.insert(0, path)

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.prod"

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

7. 在项目目录建 `.env`：

```ini
DJANGO_SECRET_KEY=线上随机密钥
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=wuweizhao.pythonanywhere.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://wuweizhao.pythonanywhere.com
DJANGO_SECURE_COOKIES=True
DJANGO_SECURE_SSL_REDIRECT=True
DJANGO_ADMIN_PASSWORD=给管理员设一个新密码
```

`DJANGO_ADMIN_PASSWORD` 这一项别省：写了它 `seed_demo` 就用你给的这道口令；不写的话脚本会随机生成一个、只在输出里显示一次，服务器上翻不回来，后面还得进 shell 重设。

8. 初始化：

```bash
python manage.py migrate
python manage.py collectstatic --noinput
mkdir -p media/covers
python manage.py seed_demo
```

9. Web 页面的 **Static files** 加两条映射：

| URL        | Directory                                |
| ---------- | ---------------------------------------- |
| `/static/` | `/home/wuweizhao/CampusLibrary/staticfiles` |
| `/media/`  | `/home/wuweizhao/CampusLibrary/media`       |

10. 点 Reload，按这个顺序验：首页出数字 → 搜索 → 注册一个读者 → 借书 → 还书 → 管理员看板出图 → 导出 Excel → 读者访问 `/manage/` 是 403 → 地址栏是 https。
11. 每个月记得回来点一下续期。

部署时容易卡住的几个地方：

- **400 Bad Request**：`ALLOWED_HOSTS` 里没写实际域名。
- **登录后立刻退出**：开了 `DJANGO_SECURE_COOKIES` 却在用 http 访问，要么换 https，要么先关掉这项。
- **样式全丢**：忘了 `collectstatic`，或者 `/static/` 映射指错了目录。
- **CSRF 校验失败**：`DJANGO_CSRF_TRUSTED_ORIGINS` 要带 `https://`，不能只写域名。

### 改完代码怎么更新线上

免费版不接 GitHub 自动部署，改完要手动推一次。顺序固定，跳一步就会出现"改了没生效"：

1. 本地提交，然后出包（只收已提交的文件）：`git archive -o ../CampusLibrary-deploy.zip HEAD`。
2. Files 页面上传到 `/home/wuweizhao/`，同名覆盖。
3. Bash 里解压、收静态文件：

```bash
cd ~ && unzip -o CampusLibrary-deploy.zip -d CampusLibrary
cd ~/CampusLibrary && workon campus
python manage.py collectstatic --noinput
```

4. Web 页面点 **Reload**，浏览器 `Ctrl + F5` 强刷。

三处踩过的坑，写下来省得再排查一遍：

- **包传一半**。3MB 的包在网页上传偶尔会断，断掉会留下一个同名半截文件，看起来像传过了。判断方法是读压缩包末尾的注释，不看文件大小：`unzip -z ~/CampusLibrary-deploy.zip`，能读出一串提交 hash 才算完整；读不出来就是没传完，删掉重传，别直接覆盖。
- **旧文件不走**。`unzip -o` 只覆盖不删除。代码里删掉的资源（比如换掉的那张山景）会一直赖在服务器上，得手动 `rm`。
- **数据不会丢，但结构会**。zip 里不含 `db.sqlite3` 和 `media/`，覆盖解压动不了书、账号和借阅记录；但改过模型就必须补一条 `python manage.py migrate`。

### 打不开的时候

先分清是平台停了还是代码坏了。如果返回的是 PythonAnywhere 自己的错误页（而不是我们项目的 404），八成是免费空间到期没续期——登录后点一下 "Run until 3 months from today" 就恢复了。免费版每个月都要点这一次，是它唯一的硬性约束。

## 安全方面做了什么

密码走 Django 自带的 PBKDF2 哈希，库里没有明文；表单一套密码强度校验，太弱的密码注册不进去。所有写操作都要求 POST 加 CSRF token，登出也是 POST，避免被一个链接带走登录态。查询都走 ORM，参数化拼 SQL；模板默认转义。

角色判断放在视图层，不靠模板藏按钮。`SECRET_KEY`、`DEBUG`、`ALLOWED_HOSTS` 全部从环境变量读，`.env` 写进了 `.gitignore`。生产配置里开了 Secure Cookie 和 `X-Frame-Options: DENY`，HSTS 可选。上传只收图片，存到 `media/covers/`，当静态文件用，不会执行。

更细的写在 `docs/隐私与安全说明.md`。

## 还没做的

- 预约和续借没做，现在只有借和还
- 逾期只提示，不罚款也不锁账号
- 手机端能看能用，但借阅记录那张表在 390px 下还是有点挤，后面想改成卡片式
- 没接邮件或站内信，到期只能自己上网页看
- Excel 只导了图书和借阅两张表，本来还想加一张月度统计

## 文档

`docs/` 下五个文件：

- `数据库设计.md`：表结构、字段约束、关系和索引
- `隐私与安全说明.md`：收了哪些数据、权限矩阵、风险和合规考虑
- `项目复盘.md`：开发过程、遇到的问题和改进方向
- `演示脚本.md`：5 分钟演示流程和答辩可能被问到的问题
- `部署清单.md`：从注册账号到验收的完整步骤，带报错对照表

界面截图在 `docs/screenshots/`，入口页、工作台、看板、图书管理、我的借阅、移动端各一张。
