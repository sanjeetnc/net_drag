import pygame
import networkx as nx
import random
import sys
from collections import deque

pygame.init()

WIDTH, HEIGHT = 1200, 800
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("ECLIPSE-NET")

FONT = pygame.font.SysFont("Arial", 16)
BIG = pygame.font.SysFont("Arial", 20)

# Colors
BG = (15,15,20)
NODE = (0,200,255)
DEAD = (255,80,80)
SELECT = (255,200,0)
EDGE = (80,80,80)
USER_PATH = (255,0,255)
OPT_PATH = (0,255,100)
PACKET = (255,255,0)
TEXT = (255,255,255)
PANEL = (30,30,35)

G = nx.Graph()
positions = {}

selected_nodes = []
dragging = None
node_count = 0
mode = "AI"

packet = None
packets_sent = 0

energy_hist = deque(maxlen=100)

# -------- GRAPH --------

def add_node(x, y):
    global node_count
    name = chr(65 + node_count)
    node_count += 1
    positions[name] = [x, y]
    G.add_node(name, energy=random.randint(60,100), active=True)

def reset():
    global node_count
    G.clear()
    positions.clear()
    selected_nodes.clear()
    node_count = 0

    for pos in [(150,400),(350,200),(350,600),(650,400),(900,400)]:
        add_node(*pos)

reset()

# -------- CONNECTION CONTROL --------

def connect_selected_nodes():
    if len(selected_nodes) >= 2:
        for i in range(len(selected_nodes)-1):
            a = selected_nodes[i]
            b = selected_nodes[i+1]
            if not G.has_edge(a,b):
                G.add_edge(a,b)

def disconnect_selected_nodes():
    if len(selected_nodes) >= 2:
        for i in range(len(selected_nodes)-1):
            a = selected_nodes[i]
            b = selected_nodes[i+1]
            if G.has_edge(a,b):
                G.remove_edge(a,b)

# -------- ROUTING --------

def ai_score(path):
    energy = sum(G.nodes[n]["energy"] for n in path)
    hops = len(path)
    return energy*0.7 + hops*0.3

def choose_optimal(src, dst):
    paths = list(nx.all_simple_paths(G, src, dst))
    best, best_score = None, float('inf')

    for p in paths:
        if any(not G.nodes[n]["active"] for n in p):
            continue

        if mode == "AI":
            score = ai_score(p)
        elif mode == "EMERGENCY":
            score = len(p)
        else:
            score = sum(G.nodes[n]["energy"] for n in p)

        if score < best_score:
            best, best_score = p, score

    return best

# -------- DRAW --------

def draw_graph():
    for e in G.edges():
        color = (0,255,150) if (e[0] in selected_nodes and e[1] in selected_nodes) else EDGE
        pygame.draw.line(screen, color, positions[e[0]], positions[e[1]], 2)

    for n,pos in positions.items():
        data = G.nodes[n]
        color = NODE if data["active"] else DEAD
        if n in selected_nodes:
            color = SELECT

        pygame.draw.circle(screen, color, pos, 25)

        e = data["energy"]
        pygame.draw.rect(screen,(50,50,50),(pos[0]-25,pos[1]+30,50,5))
        pygame.draw.rect(screen,(0,255,100),(pos[0]-25,pos[1]+30,int(50*(e/100)),5))

        txt = FONT.render(f"{n}", True, TEXT)
        screen.blit(txt,(pos[0]-10,pos[1]-35))

def draw_path(path, color, width):
    if not path: return
    for i in range(len(path)-1):
        pygame.draw.line(screen, color,
                         positions[path[i]],
                         positions[path[i+1]], width)

def draw_packet():
    global packet
    if not packet: return

    p = packet["path"]
    i = packet["i"]

    if i >= len(p)-1:
        packet = None
        return

    a = positions[p[i]]
    b = positions[p[i+1]]

    x = a[0] + (b[0]-a[0])*packet["t"]
    y = a[1] + (b[1]-a[1])*packet["t"]

    pygame.draw.circle(screen, PACKET, (int(x),int(y)), 8)

    packet["t"] += 0.04
    if packet["t"] >= 1:
        G.nodes[p[i]]["energy"] = max(0, G.nodes[p[i]]["energy"] - 10)
        packet["t"] = 0
        packet["i"] += 1

# -------- ANALYTICS --------

def path_cost(path):
    return sum(G.nodes[n]["energy"] for n in path) if path else 0

def update_energy():
    avg = sum(G.nodes[n]["energy"] for n in G.nodes)/len(G.nodes)
    energy_hist.append(avg)

def draw_chart():
    base_x, base_y = 1000, 650
    for i in range(len(energy_hist)-1):
        pygame.draw.line(screen,(0,255,150),
            (base_x+i*3, base_y-energy_hist[i]),
            (base_x+(i+1)*3, base_y-energy_hist[i+1]),2)

# -------- PANEL --------

def draw_panel(user_path, opt_path):
    pygame.draw.rect(screen, PANEL, (950,0,550,800))

    stats = [
        "ECLIPSE-NET FINAL",
        f"Mode: {mode}",
        f"Packets: {packets_sent}",
        f"User Path: {user_path}",
        f"Optimal Path: {opt_path}",
        f"User Cost: {path_cost(user_path)}",
        f"Optimal Cost: {path_cost(opt_path)}"
    ]

    for i,s in enumerate(stats):
        txt = BIG.render(s, True, TEXT)
        screen.blit(txt,(970,30+i*35))

# -------- INPUT --------

def handle_click(pos, right=False):
    global dragging

    for n,p in positions.items():
        if (pos[0]-p[0])**2 + (pos[1]-p[1])**2 < 25**2:
            if right:
                G.nodes[n]["active"] = False
            else:
                if n not in selected_nodes:
                    selected_nodes.append(n)
                dragging = n
            return

    add_node(pos[0], pos[1])

def drag_node(pos):
    if dragging:
        positions[dragging] = list(pos)

def send_packet(path):
    global packet, packets_sent
    if not path: return
    packets_sent += 1
    packet = {"path":path,"i":0,"t":0}

# -------- LOOP --------

clock = pygame.time.Clock()

while True:
    screen.fill(BG)

    user_path = selected_nodes.copy()
    opt_path = None

    if len(selected_nodes) >= 2:
        opt_path = choose_optimal(selected_nodes[0], selected_nodes[-1])

    draw_graph()
    draw_path(user_path, USER_PATH, 4)
    draw_path(opt_path, OPT_PATH, 3)
    draw_packet()
    update_energy()
    draw_chart()
    draw_panel(user_path, opt_path)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                handle_click(event.pos)
            if event.button == 3:
                handle_click(event.pos, True)

        if event.type == pygame.MOUSEBUTTONUP:
            dragging = None

        if event.type == pygame.MOUSEMOTION:
            drag_node(event.pos)

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                send_packet(user_path)

            if event.key == pygame.K_SPACE and opt_path:
                send_packet(opt_path)

            if event.key == pygame.K_c:
                selected_nodes.clear()

            if event.key == pygame.K_l:
                connect_selected_nodes()

            if event.key == pygame.K_u:
                disconnect_selected_nodes()

            if event.key == pygame.K_m:
                mode = "AI" if mode=="NORMAL" else "EMERGENCY" if mode=="AI" else "NORMAL"

            if event.key == pygame.K_r:
                reset()

    pygame.display.update()
    clock.tick(60)