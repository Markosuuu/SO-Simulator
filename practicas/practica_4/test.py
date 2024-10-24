from tabulate import tabulate

key = {'1':1,'2':2,'3':3,'4':4,'5':5}

# print(tabulate(
#     key,
#     headers="keys", 
#     tablefmt="fancy_grid"))

print(tabulate(
    {' ': ['1', '2', '3', '4'],                   # PID de los programas
     0:['RUNNING','*','*'] + ['*a'],    # Estados en tick 0
     1:['RUNNING','*','*'] + ['*b']},   # Y así...
    'keys', 
    "fancy_grid"))

'''
╒═══════════╤═══════════╕
│ strings   │   numbers │
╞═══════════╪═══════════╡
│ spam      │   41.9999 │
├───────────┼───────────┤
│ eggs      │  451      │
╘═══════════╧═══════════╛
'''