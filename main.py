import random, json, os, math
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.graphics import Color, Rectangle, Ellipse, Line
from kivy.core.text import Label as CoreLabel
from kivy.clock import Clock
from kivy.core.window import Window

Window.size = (405, 720)
W, H, SIZE = 700, 875, 35

SHOP_ITEMS = [
    ("shield", "SHIELD", 20, "Save you from one crash"),
    ("bomb", "BOMB", 15, "Clear all obstacles"),
    ("slow", "SLOW-MO", 10, "Slow snake for 8 seconds"),
    ("double", "DOUBLE", 25, "Double score next game"),
]

class Game(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.score = 0
        self.high_score = 0
        self.best_level = 1
        self.coins = 0
        self.inventory = {"shield": 0, "bomb": 0, "slow": 0, "double": 0}
        self.double_active = False
        self.slow_until = 0
        self.invincible = 0
        self.level = 1
        self.apples = 0
        self.obstacles = []
        self.snake = [(350, 455), (315, 455), (280, 455)]
        self.direction = "Right"
        self.next_direction = "Right"
        self.food = (490, 455)
        self.poison = None
        self.running = False
        self.paused = False
        self.speed = 150
        self.state = "home"
        self.skin = "green"
        self.frame = 0
        self.particles = []
        self.popups = []
        self.banner = ""
        self.banner_until = 0
        self.boss = []
        self.boss_dir = "Down"
        self.boss_hp = 0
        self.boss_moves = 0
        self.test_mode = False
        self.snapshot = None
        self.elapsed = 0
        self.text_cache = {}
        self.stars = [(random.randint(5, W-5), random.randint(5, H-5)) for _ in range(70)]
        self.score_label = None
        self.power_label = None
        self.load_save()
        Clock.schedule_interval(self.tick, 1/20)

    @property
    def save_file(self):
        return os.path.join(App.get_running_app().user_data_dir, "snake_save.json")

    def load_save(self):
        try:
            with open(self.save_file) as f:
                d = json.load(f)
            self.high_score = d.get("high_score", 0)
            self.best_level = d.get("best_level", 1)
            self.skin = d.get("skin", "green")
            self.coins = d.get("coins", 0)
            for k in self.inventory:
                self.inventory[k] = d.get("inventory", {}).get(k, 0)
        except:
            pass

    def save(self):
        if self.test_mode:
            return
        try:
            with open(self.save_file, "w") as f:
                json.dump({
                    "high_score": self.high_score,
                    "best_level": self.best_level,
                    "skin": self.skin,
                    "coins": self.coins,
                    "inventory": self.inventory
                }, f)
        except:
            pass

    def update_labels(self):
        if self.score_label:
            self.score_label.text = (
                f"Score {self.score} | Best {self.high_score} | "
                f"Level {self.level} | Coins {self.coins}"
            )
        if self.power_label:
            self.power_label.text = (
                f"BOMB x{self.inventory['bomb']}   "
                f"SLOW x{self.inventory['slow']}   "
                f"SHIELD x{self.inventory['shield']}" +
                ("   DOUBLE x2" if self.double_active else "")
            )

    # Drawing helpers: game uses 700x875 coordinates, origin top-left
    def px(self, x):
        return self.x + x * self.width / W

    def py(self, y):
        return self.y + (H - y) * self.height / H

    def sx(self, v):
        return v * self.width / W

    def sy(self, v):
        return v * self.height / H

    def col(self, hex_color):
        h = hex_color.lstrip("#")
        Color(int(h[0:2],16)/255, int(h[2:4],16)/255, int(h[4:6],16)/255, 1)

    def rect(self, x, y, w, h, color, outline=None):
        self.col(color)
        Rectangle(pos=(self.px(x), self.py(y+h)), size=(self.sx(w), self.sy(h)))
        if outline:
            self.col(outline)
            Line(rectangle=(self.px(x), self.py(y+h), self.sx(w), self.sy(h)), width=1.5)

    def ellipse(self, x, y, w, h, color, outline=None):
        self.col(color)
        Ellipse(pos=(self.px(x), self.py(y+h)), size=(self.sx(w), self.sy(h)))
        if outline:
            self.col(outline)
            Line(ellipse=(self.px(x), self.py(y+h), self.sx(w), self.sy(h)), width=1.5)

    def line(self, points, color, width=3):
        self.col(color)
        pts = []
        for x, y in points:
            pts += [self.px(x), self.py(y)]
        Line(points=pts, width=max(1, width * self.width / W), cap="round", joint="round")

    def text(self, txt, x, y, size=16, color="#ffffff", bold=True, align="center"):
        key = (txt, size, color, bold)
        if key not in self.text_cache:
            label = CoreLabel(text=txt, font_size=size, bold=bold)
            label.refresh()
            self.text_cache[key] = label.texture
        tex = self.text_cache[key]
        h = tex.height * self.width / 405
        w = tex.width * self.width / 405
        if align == "center":
            pos_x = self.px(x) - w/2
        elif align == "left":
            pos_x = self.px(x)
        else:
            pos_x = self.px(x) - w
        self.col(color)
        Rectangle(texture=tex, pos=(pos_x, self.py(y)-h/2), size=(w, h))

    def skin_color(self):
        return "#e040fb" if self.skin == "purple" else "#00ff88"

    def shade(self, i, total):
        colors = (["#f48cff","#e040fb","#ba2fd6","#8e24aa","#6a1b82","#4a1260"]
                  if self.skin == "purple" else
                  ["#7dffc4","#00ff88","#00e676","#00b359","#008f47","#006b35"])
        if total <= 1:
            return colors[0]
        return colors[int(i / max(1, total-1) * 5)]

    def theme(self):
        if self.state in ("home", "shop"):
            return "#1a2748", "#16213e"
        if self.level == 10:
            return "#2a0a12", "#1c060d"
        themes = [("#1a2748","#16213e"),("#17351f","#122a18"),
                  ("#2b1748","#21123a"),("#3d1620","#2e1018"),
                  ("#33301a","#26240f")]
        return themes[(self.level-1) % len(themes)]

    def background(self):
        light, dark = self.theme()
        for row in range(H//SIZE):
            for col in range(W//SIZE):
                self.rect(col*SIZE, row*SIZE, SIZE, SIZE,
                          light if (row+col)%2==0 else dark)
        for i, (x, y) in enumerate(self.stars):
            if (self.frame//10+i) % 3:
                self.ellipse(x, y, 3, 3, "#445577")

    def card(self, x, y, w, h):
        self.rect(x, y, w, h, "#1b2547", "#3d4b7a")

    def draw_apple(self, x, y, poison=False):
        pulse = math.sin(self.frame*0.25)*2
        if poison:
            self.ellipse(x+3, y+8, 29, 25, "#7b1fa2", "#e040fb")
            self.line([(x+17,y+9),(x+21,y+3)], "#6d4c41", 3)
            self.ellipse(x+20, y+2, 12, 8, "#43a047")
            self.text("X", x+17, y+20, 13, "#ffffff")
        else:
            self.ellipse(x+3-pulse/2, y+8-pulse/2, 29+pulse, 26+pulse,
                         "#e53935", "#ff5252")
            self.line([(x+17,y+9),(x+21,y+3)], "#6d4c41", 3)
            self.ellipse(x+20, y+2, 12, 8, "#43a047")
            self.ellipse(x+9, y+14, 6, 6, "#ffffff")

    def draw_snake_body(self, body, colors, width=29):
        centers = [(x+17, y+17) for x, y in body]
        for i in range(len(body)-1, 0, -1):
            self.line([centers[i], centers[i-1]], colors(i), width)

    def draw_snake(self):
        total = len(self.snake)
        self.draw_snake_body(self.snake, lambda i: self.shade(i, total), 28)
        hx, hy = self.snake[0]
        self.ellipse(hx+1, hy+1, 33, 33, self.shade(0, total))
        offsets = {"Right":[(7,-7),(7,7)],"Left":[(-7,-7),(-7,7)],
                   "Up":[(-7,-7),(7,-7)],"Down":[(-7,7),(7,7)]}
        cx, cy = hx+17, hy+17
        for ex, ey in offsets[self.direction]:
            self.ellipse(cx+ex-6, cy+ey-6, 12, 12, "#ffffff")
            self.ellipse(cx+ex-3, cy+ey-3, 6, 6, "#000000")

    def draw_boss(self):
        if self.level != 10 or not self.boss or self.boss_hp <= 0:
            return
        colors = ["#ff1744","#d50000","#b71c1c","#7f0000"]
        self.draw_snake_body(self.boss, lambda i: colors[min(i,3)], 34)
        hx, hy = self.boss[0]
        cx, cy = hx+17, hy+17
        self.ellipse(hx-4, hy-4, 43, 43, "#ff1744", "#7f0000")
        self.line([(cx-16,cy-12),(cx-28,cy-30),(cx-4,cy-18)], "#ffd700", 5)
        self.line([(cx+16,cy-12),(cx+28,cy-30),(cx+4,cy-18)], "#ffd700", 5)
        self.ellipse(cx-13, cy-10, 11, 11, "#ffff00")
        self.ellipse(cx+2, cy-10, 11, 11, "#ffff00")
        self.ellipse(cx-9, cy-7, 4, 4, "#000000")
        self.ellipse(cx+5, cy-7, 4, 4, "#000000")
        self.text("FINAL BOSS", 350, 22, 15, "#ff5252")
        self.rect(200, 38, 300, 20, "#330000", "#ffffff")
        self.rect(202, 40, 296*self.boss_hp/10, 16, "#ff1744")
        self.text(f"{self.boss_hp} / 10 HP", 350, 48, 11, "#ffffff")

    def draw_home(self):
        self.background()
        c = self.skin_color()
        self.rect(30, 24, 185, 52, "#1b2547", "#3d4b7a")
        self.text(f"Coins: {self.coins}", 122, 50, 17, "#ffd700")
        self.rect(485, 24, 185, 52, "#ffd700", "#ffffff")
        self.text("SHOP", 577, 50, 17, "#000000")
        self.text("NEON VIPER", 350, 125, 42, c)
        self.text("Eat. Grow. Defeat the Final Boss.", 350, 165, 14, "#aeb8d6", False)

        pts = [(180+i*SIZE, 212+int(math.sin(self.frame*0.2+i*0.9)*7)) for i in range(6)]
        for i in range(5):
            self.line([pts[i], pts[i+1]], self.shade(5-i,6), 29)
        hx, hy = pts[5]
        self.ellipse(hx-16, hy-16, 32, 32, c)
        self.ellipse(hx+1, hy-10, 10, 10, "#ffffff")
        self.ellipse(hx+1, hy+2, 10, 10, "#ffffff")
        self.ellipse(hx+4, hy-7, 5, 5, "#000000")
        self.ellipse(hx+4, hy+5, 5, 5, "#000000")
        self.draw_apple(455, 195)
        self.draw_apple(525, 195, True)

        self.card(110, 248, 480, 70)
        self.line([(350,260),(350,306)], "#3d4b7a", 2)
        self.text("BEST SCORE", 230, 268, 12, "#8fa0c9")
        self.text(str(self.high_score), 230, 295, 21, "#ffffff")
        self.text("BEST LEVEL", 470, 268, 12, "#8fa0c9")
        self.text(str(self.best_level), 470, 295, 21, "#ffffff")

        self.rect(220, 338, 260, 75, "#00c853", "#ffffff")
        self.text("> PLAY", 350, 375, 29, "#ffffff")
        self.rect(255, 428, 190, 45, "#2a0d16", "#ff1744")
        self.text("BOSS TEST", 350, 450, 15, "#ff5252")

        self.text("CHOOSE SKIN", 350, 503, 12, "#8fa0c9")
        self.rect(170, 520, 165, 60, "#00b359",
                  "#ffffff" if self.skin=="green" else "#3d4b7a")
        self.text("GREEN", 252, 550, 15, "#ffffff")
        self.rect(365, 520, 165, 60, "#8e24aa",
                  "#ffffff" if self.skin=="purple" else "#3d4b7a")
        self.text("PURPLE", 447, 550, 15, "#ffffff")

        self.card(70, 602, 560, 86)
        self.text("YOUR POWERUPS", 350, 624, 12, "#8fa0c9")
        items = [("SHIELD","shield","#40c4ff"),("BOMB","bomb","#ff9100"),
                 ("SLOW","slow","#b388ff"),("DOUBLE","double","#ffd700")]
        for (name,key,color),x in zip(items,[140,280,420,560]):
            self.text(name, x, 650, 12, color)
            self.text("x"+str(self.inventory[key]), x, 672, 16, "#ffffff")

        self.card(70, 708, 560, 140)
        self.text("HOW TO PLAY", 350, 732, 14, "#00ff88")
        self.text("Red apple: +1 score and +1 coin", 350, 762, 14, "#d7def5", False)
        self.text("Purple poison: -2 score, snake shortens", 350, 790, 14, "#d7def5", False)
        self.text("Level 10: chop 10 apples, kill the boss", 350, 818, 14, "#ff8a80")

    def draw_shop(self):
        self.background()
        self.text("POWERUP SHOP", 350, 48, 31, "#ffd700")
        self.text(f"Your coins: {self.coins}", 350, 98, 17, "#ffffff")
        self.text("Every red apple give you 1 coin", 350, 132, 14, "#00ff88", False)
        y = 160
        for key,name,price,desc in SHOP_ITEMS:
            self.card(60, y, 580, 108)
            self.text(name, 85, y+30, 18, "#ffffff", True, "left")
            self.text(desc, 85, y+62, 14, "#bbbbcc", False, "left")
            self.text(f"You get: x{self.inventory[key]}", 85, y+90, 14, "#ffd700", True, "left")
            can = self.coins >= price
            self.rect(495, y+24, 125, 60, "#00b359" if can else "#444455", "#ffffff")
            self.text(f"BUY {price}", 557, y+54, 15, "#ffffff" if can else "#999999")
            y += 122
        self.rect(200, 680, 300, 70, "#ffffff")
        self.text("< BACK", 350, 715, 19, "#000000")

    def draw_game(self):
        self.background()
        for ox,oy in self.obstacles:
            self.rect(ox+1, oy+1, 33, 33, "#5a5a6e", "#222233")
            self.line([(ox+2,oy+17),(ox+33,oy+17)], "#2c2c3d", 2)
        self.draw_apple(*self.food)
        if self.poison:
            self.draw_apple(*self.poison, poison=True)
        self.draw_boss()
        self.draw_snake()
        for p in self.particles:
            self.ellipse(p[0]-3, p[1]-3, 6, 6, p[4])
        for p in self.popups:
            self.text(p[2], p[0], p[1], 17, p[3])
        self.text(f"LEVEL {self.level}", 75, 25, 15, "#ffd700")
        if self.level < 10:
            for i in range(5):
                self.ellipse(540+i*28, 15, 20, 20,
                             "#ff5252" if i < self.apples%5 else "#445577", "#ffffff")
        if self.frame < self.banner_until:
            self.rect(140, 360, 420, 110, "#111122", "#ffd700")
            self.text(self.banner, 350, 415, 32, "#ffd700")
        if self.paused:
            self.rect(200, 380, 300, 90, "#000000", "#ffffff")
            self.text("PAUSED", 350, 425, 29, "#ffffff")
        if self.state == "gameover":
            won = self.level == 10 and self.boss_hp <= 0
            self.rect(100, 300, 500, 280, "#111122", "#ffd700" if won else "#00ff88")
            if won:
                self.text("YOU WIN!", 350, 360, 37, "#ffd700")
                self.text("You defeat the FINAL BOSS!", 350, 415, 18, "#ffffff")
                self.text("Bonus: +50 coins", 350, 455, 17, "#ffd700")
            else:
                self.text("GAME OVER", 350, 370, 37, "#ff5252")
                self.text(f"Score: {self.score}   Best: {self.high_score}", 350, 430, 18, "#ffd700", False)
                self.text(f"You reach Level {self.level}", 350, 468, 16, "#ffd700")
            self.rect(150, 495, 185, 60, "#00ff88")
            self.text("PLAY AGAIN", 242, 525, 14, "#000000")
            self.rect(365, 495, 185, 60, "#ffffff")
            self.text("HOME", 457, 525, 15, "#000000")

    def draw(self):
        self.canvas.clear()
        with self.canvas:
            if self.state == "home":
                self.draw_home()
            elif self.state == "shop":
                self.draw_shop()
            else:
                self.draw_game()

    def set_obstacles(self):
        if self.level == 1:
            self.obstacles = []
        elif self.level == 2:
            self.obstacles = [(140,140),(175,140),(140,175),(490,140),(525,140),(525,175),
                              (140,665),(140,700),(175,700),(525,665),(490,700),(525,700)]
        elif self.level == 3:
            self.obstacles = ([(x,280) for x in range(70,280,SIZE)] +
                              [(x,280) for x in range(420,630,SIZE)] +
                              [(x,595) for x in range(70,280,SIZE)] +
                              [(x,595) for x in range(420,630,SIZE)])
        elif self.level == 4:
            self.obstacles = ([(350,y) for y in range(140,350,SIZE)] +
                              [(350,y) for y in range(560,735,SIZE)] +
                              [(x,280+175) for x in range(70,245,SIZE)] +
                              [(x,455) for x in range(455,630,SIZE)])
        elif self.level == 10:
            self.obstacles = [(70,70),(70,105),(595,70),(595,105),
                              (70,735),(70,770),(595,735),(595,770)]
        else:
            self.obstacles = []
            while len(self.obstacles) < min(10+self.level*2,30):
                p = (random.randrange(0,W,SIZE), random.randrange(0,H,SIZE))
                if p not in self.snake and p not in self.obstacles:
                    self.obstacles.append(p)
        self.obstacles = [o for o in self.obstacles if o not in self.snake]

    def spawn_boss(self):
        self.boss = [(350,70),(350,35),(350,0),(315,0),(280,0),(245,0),(210,0),(175,0)]
        self.boss_dir = "Down"
        self.boss_hp = 10
        self.boss_moves = 0

    def make_food(self):
        while True:
            p = (random.randrange(0,W,SIZE), random.randrange(0,H,SIZE))
            if p not in self.snake and p not in self.obstacles and p not in self.boss:
                self.food = p
                break
        self.poison = None
        if self.level < 10 and random.random() < 0.35:
            while True:
                p = (random.randrange(0,W,SIZE), random.randrange(0,H,SIZE))
                if p not in self.snake and p != self.food and p not in self.obstacles:
                    self.poison = p
                    break

    def particles_at(self,x,y,color):
        for _ in range(16):
            self.particles.append([x,y,random.uniform(-4,4),random.uniform(-5,1),color,18])

    def restore_test(self):
        if self.test_mode and self.snapshot:
            self.coins,self.inventory,self.high_score,self.best_level = self.snapshot
            self.test_mode = False
            self.snapshot = None
            self.save()
            self.update_labels()

    def start_game(self, from_test=False):
        if self.test_mode and not from_test:
            self.restore_test()
        self.snake = [(350,455),(315,455),(280,455)]
        self.direction = self.next_direction = "Right"
        self.score = 0
        self.level = 1
        self.apples = 0
        self.speed = 150
        self.running = True
        self.paused = False
        self.state = "playing"
        self.particles = []
        self.popups = []
        self.boss = []
        self.boss_hp = 0
        self.slow_until = 0
        self.invincible = 0
        self.double_active = False
        if self.inventory["double"] > 0:
            self.inventory["double"] -= 1
            self.double_active = True
            self.save()
        self.set_obstacles()
        self.make_food()
        self.elapsed = 0
        self.update_labels()

    def start_boss_test(self):
        self.snapshot = (self.coins,self.inventory.copy(),self.high_score,self.best_level)
        self.test_mode = True
        self.start_game(from_test=True)
        self.inventory = {"shield":1,"bomb":1,"slow":1,"double":0}
        self.double_active = False
        self.level = 10
        self.apples = 45
        self.speed = 85
        self.snake = [(350-i*SIZE,455) for i in range(8)]
        self.set_obstacles()
        self.spawn_boss()
        self.make_food()
        self.banner = "FINAL BOSS TEST!"
        self.banner_until = self.frame+32
        self.update_labels()

    def go_home(self):
        self.running = False
        self.state = "home"
        self.restore_test()
        self.update_labels()

    def finish(self,won):
        self.running = False
        self.state = "gameover"
        self.high_score = max(self.high_score,self.score)
        self.best_level = max(self.best_level,self.level)
        if won:
            self.coins += 50
            for _ in range(5):
                self.particles_at(random.randint(100,600),random.randint(150,700),"#ffd700")
        self.restore_test()
        self.save()
        self.update_labels()

    def crash(self):
        if self.inventory["shield"] > 0 and self.invincible <= 0:
            self.inventory["shield"] -= 1
            length = max(3,len(self.snake))
            self.snake = [(350-i*SIZE,455) for i in range(length)]
            self.direction = self.next_direction = "Right"
            self.invincible = 12
            self.banner = "SHIELD SAVE YOU!"
            self.banner_until = self.frame+28
            self.save()
            self.update_labels()
            return True
        self.particles_at(self.snake[0][0]+17,self.snake[0][1]+17,"#ff5252")
        self.finish(False)
        return False

    def move_boss(self):
        if self.level != 10 or not self.boss or self.boss_hp <= 0:
            return True
        self.boss_moves += 1
        if self.boss_moves % 2:
            return True
        dirs = {"Up":(0,-SIZE),"Down":(0,SIZE),"Left":(-SIZE,0),"Right":(SIZE,0)}
        opp = {"Up":"Down","Down":"Up","Left":"Right","Right":"Left"}
        options = []
        for name,(dx,dy) in dirs.items():
            if name == opp[self.boss_dir]:
                continue
            p = (self.boss[0][0]+dx,self.boss[0][1]+dy)
            if not (0<=p[0]<W and 0<=p[1]<H):
                continue
            if p in self.obstacles or p in self.boss:
                continue
            dist = abs(p[0]-self.snake[0][0])+abs(p[1]-self.snake[0][1])
            options.append((dist,name,p))
        if not options:
            return True
        options.sort()
        choice = options[1] if len(options)>1 and random.random()<0.2 else options[0]
        self.boss_dir = choice[1]
        self.boss.insert(0,choice[2])
        self.boss.pop()
        if self.boss[0] == self.snake[0] and self.invincible <= 0:
            return self.crash()
        return True

    def move(self):
        if not self.running or self.paused:
            return
        self.direction = self.next_direction
        x,y = self.snake[0]
        if self.direction=="Up": y-=SIZE
        elif self.direction=="Down": y+=SIZE
        elif self.direction=="Left": x-=SIZE
        else: x+=SIZE
        head=(x,y)
        hit_wall = not (0<=x<W and 0<=y<H)
        hit_body = head in self.snake or head in self.obstacles or head in self.boss
        if hit_wall or (hit_body and self.invincible<=0):
            self.crash()
            return
        if self.invincible>0:
            self.invincible-=1
        self.snake.insert(0,head)

        if self.poison and head==self.poison:
            self.particles_at(x+17,y+17,"#e040fb")
            self.popups.append([x+17,y,"-2","#e040fb",22])
            self.score=max(0,self.score-2)
            for _ in range(3):
                if len(self.snake)>3: self.snake.pop()
            self.make_food()
        elif head==self.food:
            self.particles_at(x+17,y+17,"#ff5252")
            gained=2 if self.double_active else 1
            self.popups.append([x+17,y,"+"+str(gained),"#00ff88",22])
            self.score+=gained
            self.coins+=1
            self.apples+=1
            if self.level==10:
                self.boss_hp-=1
                self.particles_at(self.boss[0][0]+17,self.boss[0][1]+17,"#ff1744")
                self.popups.append([self.boss[0][0]+17,self.boss[0][1]-10,"BOSS -1 HP","#ff5252",26])
                if self.boss_hp<=0:
                    self.finish(True)
                    return
            elif self.apples%5==0 and self.level<10:
                self.level+=1
                self.speed=max(70,self.speed-10)
                self.set_obstacles()
                if self.level==10:
                    self.spawn_boss()
                    self.banner="FINAL BOSS!"
                else:
                    self.banner=f"LEVEL {self.level}!"
                self.banner_until=self.frame+32
            elif self.speed>70:
                self.speed-=2
            self.save()
            self.make_food()
        else:
            self.snake.pop()

        self.move_boss()
        self.update_labels()

    def tick(self,dt):
        self.frame+=1
        for p in self.particles[:]:
            p[0]+=p[2]; p[1]+=p[3]; p[3]+=0.25; p[5]-=1
            if p[5]<=0: self.particles.remove(p)
        for p in self.popups[:]:
            p[1]-=1.5; p[4]-=1
            if p[4]<=0: self.popups.remove(p)
        if self.running and not self.paused:
            self.elapsed+=dt*1000
            delay=self.speed+80 if self.frame<self.slow_until else self.speed
            if self.elapsed>=delay:
                self.elapsed=0
                self.move()
        self.draw()

    def change_dir(self,d):
        if self.state!="playing": return
        opp={"Up":"Down","Down":"Up","Left":"Right","Right":"Left"}
        if opp[d]!=self.direction:
            self.next_direction=d

    def use_bomb(self):
        if self.state=="playing" and self.inventory["bomb"]>0:
            self.inventory["bomb"]-=1
            for ox,oy in self.obstacles:
                self.particles_at(ox+17,oy+17,"#ff9100")
            self.obstacles=[]
            self.banner="BOOM!"
            self.banner_until=self.frame+22
            self.save(); self.update_labels()

    def use_slow(self):
        if self.state=="playing" and self.inventory["slow"]>0:
            self.inventory["slow"]-=1
            self.slow_until=self.frame+160
            self.banner="SLOW-MO!"
            self.banner_until=self.frame+22
            self.save(); self.update_labels()

    def toggle_pause(self):
        if self.running:
            self.paused=not self.paused

    def on_touch_down(self,touch):
        if not self.collide_point(*touch.pos):
            return False
        x=(touch.x-self.x)*W/self.width
        y=H-(touch.y-self.y)*H/self.height

        if self.state=="home":
            if 255<=x<=445 and 428<=y<=473:
                self.start_boss_test()
            elif 485<=x<=670 and 24<=y<=76:
                self.state="shop"
            elif 170<=x<=335 and 520<=y<=580:
                self.skin="green"; self.save()
            elif 365<=x<=530 and 520<=y<=580:
                self.skin="purple"; self.save()
            elif 220<=x<=480 and 338<=y<=413:
                self.start_game()
        elif self.state=="shop":
            if 200<=x<=500 and 680<=y<=750:
                self.state="home"
            else:
                yy=160
                for key,name,price,desc in SHOP_ITEMS:
                    if 495<=x<=620 and yy+24<=y<=yy+84:
                        if self.coins>=price:
                            self.coins-=price
                            self.inventory[key]+=1
                            self.save(); self.update_labels()
                        break
                    yy+=122
        elif self.state=="gameover":
            if 150<=x<=335 and 495<=y<=555:
                self.start_game()
            elif 365<=x<=550 and 495<=y<=555:
                self.go_home()
        return True

class NeonViperApp(App):
    def build(self):
        root=BoxLayout(orientation="vertical")
        title=Label(text="NEON VIPER",font_size=20,bold=True,color=(0,1,0.53,1),
                    size_hint_y=None,height=38)
        score=Label(text="",font_size=14,bold=True,size_hint_y=None,height=28)
        game=Game()
        game.score_label=score
        power=Label(text="",font_size=13,bold=True,color=(1,0.84,0,1),
                    size_hint_y=None,height=28)
        game.power_label=power

        controls=GridLayout(cols=3,size_hint_y=None,height=118,spacing=5,padding=8)
        def btn(text,fn,bg=(0.12,0.16,0.29,1)):
            b=Button(text=text,font_size=17,bold=True,background_color=bg)
            b.bind(on_press=lambda *_: fn())
            return b
        controls.add_widget(Label())
        controls.add_widget(btn("^",lambda:game.change_dir("Up")))
        controls.add_widget(Label())
        controls.add_widget(btn("<",lambda:game.change_dir("Left")))
        controls.add_widget(btn("v",lambda:game.change_dir("Down")))
        controls.add_widget(btn(">",lambda:game.change_dir("Right")))

        actions=BoxLayout(size_hint_y=None,height=52,spacing=5,padding=8)
        actions.add_widget(btn("HOME",game.go_home))
        actions.add_widget(btn("RESTART",game.start_game,(0.9,0.35,0,1)))
        actions.add_widget(btn("PAUSE",game.toggle_pause,(1,0,0,1)))
        actions.add_widget(btn("BOMB",game.use_bomb,(0.42,0.11,0.51,1)))
        actions.add_widget(btn("SLOW",game.use_slow,(0.08,0.4,0.75,1)))

        root.add_widget(title)
        root.add_widget(score)
        root.add_widget(game)
        root.add_widget(power)
        root.add_widget(controls)
        root.add_widget(actions)
        game.update_labels()
        return root

        if __name__=="__main__":
            NeonViperApp().run()
        
