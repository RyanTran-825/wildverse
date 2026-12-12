# Deploy WILDVERSE lên máy chủ Oracle Cloud (miễn phí)

Một máy chủ ảo chạy toàn bộ bằng Docker Compose: PostgreSQL (PostGIS + pgvector), backend
FastAPI, frontend Next.js, và Caddy làm cổng vào với HTTPS tự động.

```
Internet ──443──> Caddy ──> frontend (Next.js :3000) ──> backend (FastAPI :8000) ──> db (Postgres)
```

Chỉ Caddy mở cổng ra Internet (80, 443). Database và backend chỉ nói chuyện trong mạng nội bộ.

## 1. Tạo máy chủ trên Oracle Cloud

1. Đăng ký tại https://www.oracle.com/cloud/free/ (cần thẻ để xác minh, không bị trừ tiền
   khi chỉ dùng tài nguyên Always Free). **Home region** chọn gần Việt Nam (Singapore hoặc
   Tokyo) và không đổi được về sau.
2. **Compute → Instances → Create instance**:
   - Image: **Ubuntu 24.04** (bản thường, không phải Minimal).
   - Shape: **Ampere → VM.Standard.A1.Flex**, **2 OCPU, 12 GB RAM** (giới hạn Always Free hiện tại).
   - Networking: giữ VCN mặc định, bật **Assign a public IPv4 address**.
   - SSH keys: **Generate a key pair for me**, tải cả hai file key về máy.
   - Boot volume: tăng lên **100 GB** (Always Free cho tổng 200 GB).
   - Báo *Out of capacity*: thử lại sau vài giờ, hoặc đổi Availability Domain.
3. Mở cổng 80, 443: vào instance → subnet → **Security List** mặc định → **Add Ingress Rules**:
   Source CIDR `0.0.0.0/0`, IP Protocol TCP, Destination Port Range `80,443`.

## 2. Tên miền miễn phí (DuckDNS)

1. Vào https://www.duckdns.org, đăng nhập bằng GitHub hoặc Google.
2. Tạo subdomain, vd. `wildverse` → `wildverse.duckdns.org`.
3. Ô **current ip**: điền Public IP của máy chủ (xem ở trang instance), bấm **update ip**.

## 3. Cài đặt trên máy chủ

Từ PowerShell trên máy bạn (đổi đường dẫn key và IP):

```powershell
ssh -i C:\Users\LENOVO\.ssh\oracle.key ubuntu@<PUBLIC_IP>
```

Trên máy chủ:

```bash
# Ubuntu của Oracle chặn mọi cổng bằng iptables, kể cả khi Security List đã mở
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p udp --dport 443 -j ACCEPT
sudo netfilter-persistent save

# Docker
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
exit   # đăng nhập lại để quyền docker có hiệu lực
```

Đăng nhập lại rồi lấy code và tạo cấu hình:

```bash
git clone https://github.com/RyanTran-825/wildverse.git
cd wildverse
cp deploy/prod.env.example .env
openssl rand -base64 24          # dán kết quả vào POSTGRES_PASSWORD
nano .env                        # điền DOMAIN, POSTGRES_PASSWORD, GEMINI_API_KEY
```

## 4. Chuyển database từ máy bạn lên máy chủ

Database có 2,3 triệu loài: nạp lại từ đầu trên máy chủ rất lâu, nên chép nguyên database.

**Trên máy bạn** (PowerShell, trong thư mục repo, Docker đang chạy):

```powershell
# Xem dung lượng database
docker exec wildverse-db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB -c "SELECT pg_size_pretty(pg_database_size(current_database()))"'

# Xuất ra file nén (định dạng custom của pg_dump)
docker exec wildverse-db sh -c 'pg_dump -U $POSTGRES_USER -d $POSTGRES_DB -Fc -Z 6 -f /tmp/wildverse.dump'
docker cp wildverse-db:/tmp/wildverse.dump .\wildverse.dump

# Gửi lên máy chủ
scp -i C:\Users\LENOVO\.ssh\oracle.key .\wildverse.dump ubuntu@<PUBLIC_IP>:~/wildverse/
```

`wildverse.dump` không được commit (thêm vào `.gitignore` nếu cần).

**Trên máy chủ**: chỉ bật database trước, nạp dữ liệu, rồi mới bật phần còn lại (nếu bật
backend trước, nó sẽ tạo bảng rỗng và nạp dữ liệu sẽ bị trùng).

```bash
cd ~/wildverse
docker compose -f docker-compose.prod.yml up -d --build db
docker compose -f docker-compose.prod.yml cp wildverse.dump db:/tmp/wildverse.dump
docker compose -f docker-compose.prod.yml exec db sh -c \
  'pg_restore -U $POSTGRES_USER -d $POSTGRES_DB --no-owner -j 2 /tmp/wildverse.dump'
docker compose -f docker-compose.prod.yml exec db sh -c \
  'psql -U $POSTGRES_USER -d $POSTGRES_DB -c "ANALYZE"'
rm wildverse.dump
```

Thông báo dạng `extension ... already exists` khi restore là bình thường.

## 5. Chạy toàn bộ

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f caddy     # xem Caddy xin chứng chỉ HTTPS
```

Lần build đầu mất vài phút (máy ARM 2 lõi). Xong, mở `https://<DOMAIN>`.

## 6. Cập nhật phiên bản mới

Sau khi Pull Request đã gộp vào `main`:

```bash
cd ~/wildverse
git pull
docker compose -f docker-compose.prod.yml up -d --build
```

Backend tự chạy `alembic upgrade head` mỗi lần khởi động, nên migration mới được áp dụng.

## 7. Sao lưu

```bash
mkdir -p ~/backups
docker compose -f docker-compose.prod.yml exec -T db sh -c \
  'pg_dump -U $POSTGRES_USER -d $POSTGRES_DB -Fc -Z 6' > ~/backups/wildverse-$(date +%F).dump
```

Tải bản sao lưu về máy bằng `scp` định kỳ: máy chủ miễn phí không đi kèm sao lưu.

## Xử lý sự cố

| Hiện tượng | Kiểm tra |
|---|---|
| Không vào được trang | Security List đã mở 80/443? Đã chạy các lệnh `iptables`? DuckDNS đúng IP? |
| Caddy báo lỗi chứng chỉ | `logs caddy`; tên miền phải trỏ đúng IP và cổng 80 phải mở |
| Trang báo không kết nối được backend | `logs backend`; thường do database chưa sẵn sàng hoặc sai mật khẩu |
| Hết RAM khi build | Build lần lượt: `up -d --build backend`, rồi `frontend` |
