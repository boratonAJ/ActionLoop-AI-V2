# Troubleshooting Guide

Solutions for common issues.

## 🐳 Docker Issues

### Docker not running
```bash
# macOS/Windows: Start Docker Desktop
# Linux: sudo systemctl start docker

# Verify
docker --version
docker-compose --version
```

### Port already in use
```bash
# Find process using port 8000
lsof -i :8000

# Kill it
kill -9 <PID>

# Or restart Docker
docker-compose down
docker-compose up -d
```

### Cannot connect to Docker daemon
```bash
# Check Docker socket
ls -la /var/run/docker.sock

# Restart Docker daemon
sudo systemctl restart docker  # Linux
# Or restart Docker Desktop    # macOS/Windows
```

---

## 🗄️ Database Issues

### Cannot connect to database
```bash
# Check if database container is running
docker-compose ps | grep db

# Restart database
docker-compose restart db

# Check logs
docker-compose logs db
```

### Database locked
```bash
# Restart database
docker-compose restart db

# Or reset completely
docker-compose down -v
docker-compose up -d
```

### Migration errors
```bash
# Check current migration status
docker-compose exec -T api alembic current

# View migration history
docker-compose exec -T api alembic history

# Reset migrations (caution: deletes data)
docker-compose exec -T api alembic downgrade base
docker-compose exec -T api alembic upgrade head
```

---

## 🌐 Network Issues

### Cannot reach http://localhost:8000
```bash
# Check if API is running
docker-compose ps | grep api

# Check API logs
docker-compose logs api

# Verify port mapping
docker-compose port api 8000

# Test from container
docker-compose exec -T api curl http://localhost:8000/api/health
```

### Cannot reach http://localhost:8080
```bash
# Check if web UI is running
docker-compose ps | grep web

# Check web logs
docker-compose logs web

# Verify port mapping
docker-compose port web 8080

# Test from container
docker-compose exec -T web curl http://localhost:8080
```

### Timeout errors
```bash
# Increase health check timeout in docker-compose.yml
healthcheck:
  test: ["CMD", "curl", "-f", "http://localhost:8000/api/health"]
  interval: 30s
  timeout: 10s  # Increase this
  retries: 3

# Restart
docker-compose down
docker-compose up -d
```

---

## 🔧 Application Issues

### API returning 500 errors
```bash
# Check API logs
docker-compose logs -f api

# Common causes:
# 1. Database connection failed
# 2. Redis connection failed
# 3. Environment variables missing

# Verify connections
docker-compose exec -T api python -c "
import os
print('DB:', os.getenv('DATABASE_URL'))
print('Redis:', os.getenv('REDIS_URL'))
"
```

### Web UI not loading
```bash
# Check web logs
docker-compose logs -f web

# Clear browser cache
# Try private/incognito window

# Check if API is accessible from web
docker-compose exec -T web curl http://api:8000/api/health
```

### Services won't start
```bash
# Check all logs
docker-compose logs

# Common issues:
# 1. Port conflict
# 2. Memory insufficient
# 3. Invalid configuration

# Full restart
docker-compose down -v
docker-compose up -d
```

---

## 💾 Data Issues

### Lost data after restart
```bash
# Verify volumes exist
docker volume ls | grep actionloop

# If missing, data is lost
# To prevent: docker-compose down (not down -v)
```

### Backup database
```bash
# Backup
docker-compose exec db pg_dump -U actionloop actionloop > backup.sql

# Restore
docker-compose exec -T db psql -U actionloop actionloop < backup.sql
```

### Database corruption
```bash
# Check database integrity
docker-compose exec -T db psql -U actionloop -c "VACUUM ANALYZE;"

# If corrupt, full reset:
docker-compose down -v
docker-compose up -d
# Data is lost, app reinitializes
```

---

## 🔐 Authentication Issues

### Cannot login with demo credentials
```bash
# Verify user exists
docker-compose exec -T db psql -U actionloop -c "SELECT * FROM users LIMIT 1;"

# Check password format
# Should be in format: email@domain / password

# Reinitialize demo accounts
docker-compose restart initialize
```

### Session errors
```bash
# Clear browser cookies
# Private/incognito window

# Check Redis
docker-compose exec -T redis redis-cli DBSIZE
docker-compose exec -T redis redis-cli FLUSHDB

# Restart
docker-compose restart api
```

---

## 📊 Performance Issues

### High CPU usage
```bash
# Check resource usage
docker stats

# Identify heavy service
# Restart it
docker-compose restart api

# Check logs for errors
docker-compose logs api
```

### High memory usage
```bash
# Check Docker memory limit
docker info | grep Memory

# Increase if needed:
# Docker Desktop: Preferences → Resources
# Or adjust docker-compose.yml

services:
  api:
    deploy:
      resources:
        limits:
          memory: 1G
```

### Disk space full
```bash
# Check usage
df -h

# Clean Docker
docker system prune -a
docker volume prune

# Remove old images
docker image prune -a
```

---

## 🌍 OCI Deployment Issues

### Deployment fails
```bash
# Check workflow logs
gh run view <run-id> --log

# Verify secrets
gh secret list -R boratonAJ/ActionLoop-AI-V2 | grep OCI_

# Common issues:
# 1. Invalid credentials
# 2. Quota exceeded
# 3. Network error
```

### Cannot SSH into instance
```bash
# Verify key permissions
chmod 600 ~/.ssh/id_rsa

# Check security group allows SSH (port 22)
# Try with more verbose output
ssh -vvv -i ~/.ssh/id_rsa ubuntu@<IP>
```

### Application not accessible via public IP
```bash
# Verify instance is running
# OCI Console → Instances

# Check security list allows ports 80, 443, 8000, 8080
# OCI Console → Virtual Cloud Networks → Security Lists

# Ping public IP
ping <PUBLIC_IP>

# SSH in and check services
ssh -i ~/.ssh/id_rsa ubuntu@<PUBLIC_IP>
docker-compose ps
```

---

## 🔍 Debugging

### Enable debug mode
```bash
# Set in .env
DEBUG=true

# Restart
docker-compose down
docker-compose up -d
```

### View detailed logs
```bash
# All services
docker-compose logs

# Since specific time
docker-compose logs --since 10m

# Tail specific service
docker-compose logs -f api --tail=50
```

### Interactive troubleshooting
```bash
# Shell into API
docker-compose exec api bash

# Shell into database
docker-compose exec db bash

# Run Python directly
docker-compose exec -T api python

# Check network
docker-compose exec -T api curl http://redis:6379
docker-compose exec -T api psql postgresql://actionloop:actionloop@db:5432/actionloop
```

---

## 📋 Checklist Before Support

Before asking for help:

- [ ] Docker and Docker Compose installed
- [ ] No port conflicts (`lsof -i :8000`)
- [ ] Enough disk space (`df -h`)
- [ ] Enough memory (`free -h`)
- [ ] All services running (`docker-compose ps`)
- [ ] Checked logs (`docker-compose logs`)
- [ ] Tried restart (`docker-compose restart`)
- [ ] Tried full reset (`docker-compose down -v && docker-compose up -d`)

---

## 🆘 Still Stuck?

1. Check [docs/README.md](../README.md)
2. Search issues: https://github.com/boratonAJ/ActionLoop-AI-V2/issues
3. Create new issue with:
   - Your system (macOS/Windows/Linux)
   - Docker version
   - Full error output
   - Steps to reproduce

