balance = int(input())

if balance >= 10000:
    interest = balance * 5 // 100
else:
    interest = balance * 3 // 100

print(interest)
