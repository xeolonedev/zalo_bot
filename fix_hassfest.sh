cd ~/zalo_bot/custom_components/zalo_bot || exit 1
python3 - <<'PY'
p="services.yaml"; s=open(p).read()
s=s.replace("    device:\n      integration: zalo_bot\n",""); open(p,"w").write(s)
for l in ("en","vi"):
    p=f"translations/{l}.json"; s=open(p).read()
    s=s.replace("https://bot.zaloplatforms.com","{bot_platform_url}",1); open(p,"w").write(s)
p="config_flow.py"; s=open(p).read()
old='''            data_schema=_platform_schema(platform, with_token=True),
            errors=errors,
        )'''
new='''            data_schema=_platform_schema(platform, with_token=True),
            errors=errors,
            description_placeholders={"bot_platform_url": "https://bot.zaloplatforms.com"},
        )'''
assert old in s; s=s.replace(old,new,1); open(p,"w").write(s)
PY
cd ~/zalo_bot && git diff --stat
