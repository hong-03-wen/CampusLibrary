# 校园图书借阅平台

《Python 项目构建与系统实践》期末大作业，选题三。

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

## 目录结构

```
CampusLibrary/
├── manage.py
├── requirements.txt
├── venv/                      # 虚拟环境
├── .env.example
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
│   └── management/commands/seed_demo.py
├── analytics/                 # 统计与导出
├── templates/
├── static/
│   ├── css/app.css
│   └── vendor/                # Bootstrap、Chart.js 本地副本
├── media/                     # 上传的封面
└── docs/
```

三个 App 的分工很简单：accounts 管人和角色，library 管书和借还，analytics 管统计和导出。settings 拆成三份是因为本地要 DEBUG、线上要安全配置，混在一起容易漏。

## 本地怎么跑

依赖装在项目自己的 `venv/` 里，没往系统 Python 里装。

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
python manage.py seed_demo  # 造一批演示图书、账号和借阅记录
python manage.py runserver 8010
```

然后打开 <http://127.0.0.1:8010/>。端口可以自己换，不写就是 8000。

演示账号：

| 角色  | 用户名           | 密码            |
| --- | ------------- | ------------- |
| 读者  | `reader_demo` | `Reader@2026` |
| 管理员 | `hongwen_03`  | `change-me-please`  |

想重新造数据跑 `python manage.py seed_demo --fresh`，会清掉现有的图书、分类和演示账号。这两个账号只是给演示用的，正式上线前记得改密码或者删掉——尤其是管理员这个，密码跟用户名太像了，只适合课堂演示。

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

33 个用例，跑一遍十来秒。

写得最细的是借还这块：借书扣库存、重复借被拦、没库存被拦、超过上限被拦、还书回补库存、重复归还被拦、还别人的书返回 403、用 GET 请求借书被拒（405）。其余覆盖注册（重复邮箱、弱密码）、检索和筛选、我的借阅数据隔离、导出权限和 xlsx 文件头。

## 部署

Heroku 现在没有免费额度了，换成 PythonAnywhere 的免费 Web App。免费版给 1 个 Web App、512MB 磁盘、每天 100 CPU 秒，另外免费应用每个月要手动点一次续期，忘了会停站。

1. 注册账号，站点域名是 `https://用户名.pythonanywhere.com`。
2. 代码推到 GitHub 公开仓库，或者打包上传后在 Bash 控制台解压。
3. Web → Add a new web app → 选 **Manual configuration**，别选 Django 向导，那个版本比较旧。
4. Bash 控制台里：

```bash
git clone https://github.com/你的账号/CampusLibrary.git
cd CampusLibrary
mkvirtualenv --python=/usr/bin/python3.10 venv
pip install -r requirements.txt
```

1. Web 页面把 **Virtualenv** 填成 `/home/用户名/.virtualenvs/venv`。
2. 编辑 WSGI 配置，整个换成：

```python
import os
import sys

path = "/home/用户名/CampusLibrary"
if path not in sys.path:
    sys.path.insert(0, path)

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.prod"

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

1. 在项目目录建 `.env`：

```ini
DJANGO_SECRET_KEY=线上随机密钥
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=用户名.pythonanywhere.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://用户名.pythonanywhere.com
DJANGO_SECURE_COOKIES=True
```

1. 初始化：

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py seed_demo
python manage.py createsuperuser
```

1. Web 页面的 **Static files** 加两条映射：

| URL        | Directory                             |
| ---------- | ------------------------------------- |
| `/static/` | `/home/用户名/CampusLibrary/staticfiles` |
| `/media/`  | `/home/用户名/CampusLibrary/media`       |

1. 点 Reload，把首页、登录、借书、看板、导出都点一遍。
2. 每个月记得回来点一下续期。

部署时容易卡住的几个地方：

- **400 Bad Request**：`ALLOWED_HOSTS` 里没写实际域名。
- **登录后立刻退出**：开了 `DJANGO_SECURE_COOKIES` 却在用 http 访问，要么换 https，要么先关掉这项。
- **样式全丢**：忘了 `collectstatic`，或者 `/static/` 映射指错了目录。
- **CSRF 校验失败**：`DJANGO_CSRF_TRUSTED_ORIGINS` 要带 `https://`，不能只写域名。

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

`docs/` 下四个文件：

- `数据库设计.md`：表结构、字段约束、关系和索引
- `隐私与安全说明.md`：收了哪些数据、权限矩阵、风险和合规考虑
- `项目复盘.md`：开发过程、遇到的问题和改进方向
- `演示脚本.md`：5 分钟演示流程和答辩可能被问到的问题
