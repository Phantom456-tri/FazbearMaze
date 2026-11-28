from pygame import *
import os
import random
from collections import deque

# =====================================================================
#  SETTINGS - change these numbers to make the game easier or harder
# =====================================================================
FULL_SCREEN = True              # False = normal window (Esc always quits the game)
FPS = 60

CELL_W = 86                     # size of one maze cell in pixels
CELL_H = 77
WALL = 10                       # wall thickness in pixels

MAZE_SEED = None                # None = a brand new maze every game, a number = always the same maze
LOOP_FRACTION = 0.30            # extra openings as a share of all cells = alternate paths
                                # (more = more routes to choose from, less = harder)
MAZE_TRIES = 20                 # mazes built per game; the one with the longest route is used

SPRITE_SIZE = (44, 64)          # size of the pictures on screen
PLAYER_HIT = (26, 40)           # hitboxes are smaller than the pictures,
ENEMY_HIT = (30, 46)            # so collisions feel fair
GOAL_HIT = (40, 56)
PLAYER_SPEED = 3                # pixels per frame (60 frames per second)

WALL_COLOR = (132, 82, 147)
WALL_EDGE = (82, 40, 100)

# One line per enemy: (image, speed, sight)
#   speed = pixels per frame (you move at 3)
#   sight = how many cells away (along the corridors) it notices you and starts following you
# Add or delete lines to change the number of enemies.
ENEMY_SPEED = 2.5               # normal enemies (you move at 3, so you are still a bit faster)
FAST_SPEED = 3.3                # Foxy: faster than you, but he only notices you up close

ENEMY_TYPES = [
    ("Villain.png",          ENEMY_SPEED, 6),
    ("Bonnie-the-Bunny.png", ENEMY_SPEED, 6),
    ("chica-chicken.png",    ENEMY_SPEED, 6),
    ("golden-freddy.png",    ENEMY_SPEED, 6),
    ("Foxy-the-Pirate.png",  FAST_SPEED,  3),
    ("Foxy-the-Pirate.png",  FAST_SPEED,  3),
    ("endo-01.png",          ENEMY_SPEED, 4),
    ("endo-01.png",          ENEMY_SPEED, 4),
    ("Bonnie-the-Bunny.png", ENEMY_SPEED, 4),
    ("chica-chicken.png",    ENEMY_SPEED, 4),
    ("Villain.png",          ENEMY_SPEED, 3),
    ("golden-freddy.png",    ENEMY_SPEED, 3),
    ("golden-freddy.png",    ENEMY_SPEED, 4),
    ("Villain.png",          ENEMY_SPEED, 4),
    ("Bonnie-the-Bunny.png", ENEMY_SPEED, 3),
    ("chica-chicken.png",    ENEMY_SPEED, 3),
]
GIVE_UP_EXTRA = 3               # an enemy keeps following you until you are this many
                                # cells further away than its sight, then it gives up

# ---------------------------------------------------------------------
#  Screen size -> maze size (the maze always fills the whole screen)
# ---------------------------------------------------------------------
init()
if FULL_SCREEN:
    try:
        screen_w, screen_h = display.get_desktop_sizes()[0]
    except Exception:
        info = display.Info()
        screen_w, screen_h = info.current_w, info.current_h
else:
    screen_w, screen_h = 1204, 693

COLS = min(max(screen_w // CELL_W, 12), 40)     # maze size, in cells
ROWS = min(max(screen_h // CELL_H, 8), 24)
win_width = COLS * CELL_W
win_height = ROWS * CELL_H
GRID_Y = 0
EXTRA_OPENINGS = int(COLS * ROWS * LOOP_FRACTION)

START_CELL = (0, ROWS - 1)      # bottom-left; the goal is picked when the maze is built

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def asset(file_name):
    """Full path of an image that sits next to this script."""
    return os.path.join(BASE_DIR, file_name)


# =====================================================================
#  MAZE
#  The maze is a grid of cells. passages[cell] = set of neighbouring
#  cells you can walk to (no wall in between).
# =====================================================================
def neighbours(cell):
    c, r = cell
    for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if 0 <= c + dc < COLS and 0 <= r + dr < ROWS:
            yield (c + dc, r + dr)


def generate_maze(rng):
    """Random maze (depth-first search) plus extra openings for alternate paths."""
    passages = {(c, r): set() for c in range(COLS) for r in range(ROWS)}

    visited = {START_CELL}
    stack = [START_CELL]
    while stack:
        cell = stack[-1]
        options = [n for n in neighbours(cell) if n not in visited]
        if options:
            nxt = rng.choice(options)
            passages[cell].add(nxt)
            passages[nxt].add(cell)
            visited.add(nxt)
            stack.append(nxt)
        else:
            stack.pop()

    # knock down walls so there are loops and several routes
    closed = [(a, b) for a in passages for b in neighbours(a)
              if b not in passages[a] and a < b]
    rng.shuffle(closed)
    for a, b in closed[:EXTRA_OPENINGS]:
        passages[a].add(b)
        passages[b].add(a)
    return passages


def distances_from(source, passages):
    """How many cells away every cell is from `source` (breadth-first search)."""
    dist = {source: 0}
    queue = deque([source])
    while queue:
        cell = queue.popleft()
        for n in passages[cell]:
            if n not in dist:
                dist[n] = dist[cell] + 1
                queue.append(n)
    return dist


def make_maze(rng):
    """Build several mazes, keep the one with the longest route, and put the goal
    in the cell that is furthest from the start."""
    best = None
    for _ in range(MAZE_TRIES):
        maze = generate_maze(rng)
        dist = distances_from(START_CELL, maze)
        far = max(dist.values())
        if best is None or far > best[0]:
            best = (far, maze, dist)
    far, maze, dist = best
    goal = rng.choice([c for c in sorted(dist) if dist[c] == far])
    return maze, goal


def build_walls(passages):
    """Turn the closed sides of every cell into wall rectangles."""
    half = WALL // 2
    walls = []
    for c in range(COLS):
        for r in range(ROWS):
            x = c * CELL_W
            y = GRID_Y + r * CELL_H
            if (c + 1, r) not in passages[(c, r)]:      # wall on the right side
                walls.append(Rect(x + CELL_W - half, y - half, WALL, CELL_H + WALL))
            if (c, r + 1) not in passages[(c, r)]:      # wall on the bottom side
                walls.append(Rect(x - half, y + CELL_H - half, CELL_W + WALL, WALL))
            if c == 0:                                   # left border
                walls.append(Rect(x - half, y - half, WALL, CELL_H + WALL))
            if r == 0:                                   # top border
                walls.append(Rect(x - half, y - half, CELL_W + WALL, WALL))
    return walls


def cell_center(cell):
    c, r = cell
    return (c * CELL_W + CELL_W // 2, GRID_Y + r * CELL_H + CELL_H // 2)


def cell_at(pos):
    x, y = pos
    c = min(max(x // CELL_W, 0), COLS - 1)
    r = min(max((y - GRID_Y) // CELL_H, 0), ROWS - 1)
    return (c, r)


# =====================================================================
#  COLLISION
#  Move one axis at a time and push the hitbox back out of any wall it
#  touched. That makes walls solid and lets you slide along them
#  instead of getting stuck or dying.
# =====================================================================
def move_and_collide(hitbox, dx, dy, walls):
    if dx:
        hitbox.x += dx
        hits = [walls[i] for i in hitbox.collidelistall(walls)]
        if hits:
            if dx > 0:
                hitbox.right = min(w.left for w in hits)
            else:
                hitbox.left = max(w.right for w in hits)
    if dy:
        hitbox.y += dy
        hits = [walls[i] for i in hitbox.collidelistall(walls)]
        if hits:
            if dy > 0:
                hitbox.bottom = min(w.top for w in hits)
            else:
                hitbox.top = max(w.bottom for w in hits)


# =====================================================================
#  SPRITES
# =====================================================================
class GameSprite(sprite.Sprite):
    def __init__(self, player_image, center, hit_size, player_speed):
        super().__init__()
        picture = image.load(asset(player_image)).convert_alpha()
        self.image = transform.scale(picture, SPRITE_SIZE)
        self.speed = player_speed

        # the hitbox is what collides; the picture is only drawn around it
        self.hitbox = Rect(0, 0, *hit_size)
        self.hitbox.center = center

    def reset(self):
        window.blit(self.image, self.image.get_rect(center=self.hitbox.center))


class Player(GameSprite):
    def update(self):
        keys = key.get_pressed()
        dx = dy = 0
        if keys[K_a] or keys[K_LEFT]:
            dx -= self.speed
        if keys[K_d] or keys[K_RIGHT]:
            dx += self.speed
        if keys[K_w] or keys[K_UP]:
            dy -= self.speed
        if keys[K_s] or keys[K_DOWN]:
            dy += self.speed
        move_and_collide(self.hitbox, dx, dy, walls)


class Enemy(GameSprite):
    """Walks from cell to cell along the maze corridors.

    - Wandering: it walks around the maze and only turns back at dead ends.
    - Following: when you get within `sight` cells (along the corridors) it
      takes the shortest path to you, and keeps following until you get
      GIVE_UP_EXTRA cells further away than that.
    """
    def __init__(self, player_image, cell, player_speed, sight):
        super().__init__(player_image, cell_center(cell), ENEMY_HIT, player_speed)
        self.sight = sight
        self.fx, self.fy = self.hitbox.center    # exact position, so decimal speeds work
        self.chasing = False
        self.target = None      # cell it is walking towards
        self.previous = None    # cell it just came from

    def pick_target(self, here, dist_map):
        options = list(passages[here])
        if self.chasing:
            self.target = min(options, key=lambda n: dist_map[n])
        else:
            forward = [n for n in options if n != self.previous]
            self.target = random.choice(forward or options)
        self.previous = here

    def update(self, player_hitbox, dist_map):
        here = cell_at(self.hitbox.center)
        player_cell = cell_at(player_hitbox.center)

        # notice the player when close, give up when far away
        distance = dist_map.get(here, 999)
        if distance <= self.sight:
            self.chasing = True
        elif distance > self.sight + GIVE_UP_EXTRA:
            self.chasing = False

        if self.chasing and here == player_cell:
            # same cell as you: go straight for you
            dest = player_hitbox.center
            self.target = None
        else:
            if self.target is None or self.hitbox.center == cell_center(self.target):
                self.pick_target(here, dist_map)
            dest = cell_center(self.target)

        dx = max(-self.speed, min(self.speed, dest[0] - self.fx))
        dy = max(-self.speed, min(self.speed, dest[1] - self.fy))
        self.fx += dx
        self.fy += dy
        self.hitbox.center = (round(self.fx), round(self.fy))


def place_enemies(passages, rng):
    """Put every enemy in its own cell, away from the start and from the goal."""
    from_start = distances_from(START_CELL, passages)
    from_goal = distances_from(GOAL_CELL, passages)
    cells = [c for c in passages if from_goal[c] >= 3]
    rng.shuffle(cells)

    placed = []
    used = set()
    for file_name, speed, sight in ENEMY_TYPES:
        for cell in cells:
            if cell not in used and from_start[cell] >= 8:
                used.add(cell)
                placed.append(Enemy(file_name, cell, speed, sight))
                break
    return placed


# =====================================================================
#  WINDOW AND GAME OBJECTS
# =====================================================================
display.set_caption("Labyrinth_Jose-V.R")
try:
    window = display.set_mode((win_width, win_height),
                              FULLSCREEN | SCALED if FULL_SCREEN else 0)
except Exception:
    window = display.set_mode((win_width, win_height))
if FULL_SCREEN:
    mouse.set_visible(False)

background = transform.scale(image.load(asset('Background.png')).convert(),
                             (win_width, win_height))

hint_font = font.Font(None, 40)


def new_game(seed=None):
    """Build a brand new maze, player, goal and enemies.
    seed=None gives a different maze every time."""
    global passages, GOAL_CELL, walls, static_layer, packman, final_sprite, enemies

    rng = random.Random(seed)
    passages, GOAL_CELL = make_maze(rng)
    walls = build_walls(passages)

    # background + walls are drawn once and reused every frame
    static_layer = background.copy()
    for w in walls:
        draw.rect(static_layer, WALL_EDGE, w)
    for w in walls:
        draw.rect(static_layer, WALL_COLOR, w.inflate(-4, -4))

    packman = Player('Hero.png', cell_center(START_CELL), PLAYER_HIT, PLAYER_SPEED)
    final_sprite = GameSprite('feddy.png', cell_center(GOAL_CELL), GOAL_HIT, 0)
    enemies = place_enemies(passages, rng)


new_game(MAZE_SEED)     # the first game (MAZE_SEED = None -> random maze)


def show_end_screen(file_name):
    """Show the Game Over / You won picture as large as fits, without stretching it."""
    img = image.load(asset(file_name)).convert()
    w, h = img.get_size()
    factor = min(win_width / w, win_height / h)
    size = (int(w * factor), int(h * factor))
    window.fill((0, 0, 0))
    window.blit(transform.scale(img, size),
                ((win_width - size[0]) // 2, (win_height - size[1]) // 2))

    # hint in the bottom-right corner
    text = "R = new maze     Esc = quit"
    label = hint_font.render(text, True, (255, 255, 255))
    shadow = hint_font.render(text, True, (0, 0, 0))
    x = win_width - label.get_width() - 30
    y = win_height - label.get_height() - 20
    window.blit(shadow, (x + 2, y + 2))
    window.blit(label, (x, y))


# =====================================================================
#  MAIN LOOP
# =====================================================================
def main():
    clock = time.Clock()
    finish = False
    run = True
    last_cell = None
    dist_map = {}

    while run:
        clock.tick(FPS)

        for e in event.get():
            if e.type == QUIT:
                run = False
            if e.type == KEYDOWN and e.key == K_ESCAPE:
                run = False
            if e.type == KEYDOWN and e.key == K_r:
                new_game()              # R: restart with a brand new maze
                finish = False
                last_cell = None

        if not finish:
            packman.update()

            # distances from the player to every cell (only when the player changes cell)
            player_cell = cell_at(packman.hitbox.center)
            if player_cell != last_cell:
                dist_map = distances_from(player_cell, passages)
                last_cell = player_cell

            for enemy in enemies:
                enemy.update(packman.hitbox, dist_map)

            window.blit(static_layer, (0, 0))
            final_sprite.reset()
            for enemy in enemies:
                enemy.reset()
            packman.reset()

            if any(packman.hitbox.colliderect(en.hitbox) for en in enemies):
                finish = True
                show_end_screen('Game Over.png')
            elif packman.hitbox.colliderect(final_sprite.hitbox):
                finish = True
                show_end_screen('You won.png')

        display.update()

    quit()


if __name__ == "__main__":
    main()
