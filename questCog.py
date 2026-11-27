import asyncio
from discord.ext import commands
from discord import app_commands
from discord.app_commands import Choice
from dbhelper import Database
import math
import pmd_quest_text as pmd

import random

# TODO: wanted final output:
#  Requested by: Pokemon
#  Objective: Recover their lost item
#  Reward: Money¥ + ??? (item, etc)
#  Difficulty: Starter - Champion

# good sources: view-source:https://syphist.com/pmd/rt/wondermail.html
# view-source:https://web.archive.org/web/20080912161910/http://www.upokecenter.com/games/dungeon2/guides/wondermail.php
# prices: https://mysterydungeon.fandom.com/wiki/Explorers/Items

ranks = ['Starter', 'Rookie', 'Standard', 'Advanced', 'Expert', 'Ace', 'Master', 'Champion']
prices = [0, 50, 100, 500, 1000, 2500, 4000, 4500]

quests = [
    [pmd.RescueTitle, pmd.Rescue, pmd.RescueP2],
    [pmd.FindSomeoneTitle, pmd.FindSomeone, pmd.FindSomeoneP2],
    [pmd.EscortTitle, pmd.Escort, pmd.EscortP2],
    [['I\'ve lost my {item}, please retrieve it!'], pmd.FindItem, pmd.FindItemP2],
    [[pmd.DeliverTitle, pmd.DeliverTitle2], pmd.FindItem, pmd.FindItemP2],
    [['{target} stole my {item}!'],['{target} is a thief!'], ['Help me get my {item} back!']],
    [['Arrest {target}!'],['{target} is a wanted criminal!'], ['Please bring {target} to justice!']]
]

class Quests(commands.Cog):

    def __init__(self, bot):
        self.bot = bot
        self.db = Database()
        self.socials = [x[0] for x in self.bot.socials[:]]
        self.skills = [x[0] for x in self.bot.skills[:]]
        self.attributes = ['Strength', 'Dexterity', 'Vitality', 'Special', 'Insight']
        self.special_attributes = ['Lucky', 'Magic']
        self.fabric_types = ['Mouth Piece', 'Band', 'Scarf', 'Ribbon', 'Belt', 'Necklace', 'Hat']

    def cog_unload(self):
        self.db.connection.close()

    # get random poke from the given rank
    # TODO: should this include gen 8+?
    def get_poke(self, rank):
        query = f'SELECT name FROM pkmnStats WHERE rank="{rank}"' \
                f' AND generation BETWEEN 1 AND 8 ORDER BY RANDOM() LIMIT 1'

        return (self.db.custom_query(query))[0][0]

    # in: price range
    # out: random item (if no item in range choose random from lower bracket)
    def get_item(self, price, upper_price = -1):
        query = "SELECT name, pmd_price FROM pkmnItems WHERE CAST(pmd_price as integer)"
        if upper_price < 1:
            upper_price = 1
        if abs(upper_price - price) < 50:
            price -= 50
            upper_price += 50
        if price < 1:
            price = 1
        query += f' BETWEEN {price} AND {upper_price} ORDER BY RANDOM() LIMIT 1'
        results = self.db.custom_query(query)

        avg_price = (price + upper_price) // 2
        if not results:
            return ('???', avg_price)

        item_name, item_price = results[0]
        try:
            remaining = avg_price - int(item_price)
        except (TypeError, ValueError):
            remaining = avg_price
        return (item_name, remaining)

    def get_prefix(self, lst):
        output = {}
        for name in lst:
            if name in output:
                output[name]+=1
            else:
                output[name]=1
        outstr = ''
        for item, value in list(output.items()):
            outstr += f'{item}{("+" + str(value)) if value > 1 else ""}, '
        return outstr[:-2] #truncate the trailing ', '

    def get_stat_equipment(self, price_lower, price_higher):
        # price for 1 social: 50, 1 skill: 100, 2 random skills: 600, 1 attribute: 1000, 2 socials: 1200,
        # 3 random skills: 2000, 2 attributes: 2400, 4 random skills: 3000

        #Note: removing everything above 2 socials for potential balance reasons.
        item = random.choice(self.fabric_types) + ' of '
        new_price = (price_lower + price_higher) // 2
        rand = random.random()
        if new_price < 60 or rand < .1:
            item += random.choice(self.socials)
            new_price -= 50
        elif new_price < 110 or rand < .2:
            item += random.choice(self.skills)
            new_price -= 100
        elif new_price < 510 or rand < .3:
            item += self.get_prefix([random.choice(self.skills) for _ in range(2)])
            new_price -= 500
        elif new_price < 1010 or rand < .4:
            item += random.choice(self.attributes)
            new_price -= 1000
        elif new_price < 1210 or rand < .5:
            item += self.get_prefix([random.choice(self.socials) for _ in range(2)])
            new_price -= 1200
        else:
            item = random.choice(self.special_attributes) + ' ' + random.choice(self.fabric_types)
            new_price -= 2000
        # elif new_price < 2010 or rand < .35:
        #     item += self.get_prefix([random.choice(self.skills) for _ in range(3)])
        #     new_price -= 2000
        # elif new_price < 2410 or rand < .4:
        #     item += self.get_prefix([random.choice(self.attributes) for _ in range(2)])
        #     new_price -= 2400
        # elif new_price < 3010:
        #     item += self.get_prefix([random.choice(self.skills) for _ in range(4)])
        #     new_price -= 3000
        return item, new_price

    # in: quest parameters
    # out: estimated rank (Starter - Champion), item reward and/or money
    def estimate_reward(self, include_garmets, price_lower, price_upper) -> str:
        if include_garmets and random.random() < .2:
            item, price = self.get_stat_equipment(price_lower, price_upper)
        else:
            item, price = self.get_item(price_lower, price_upper)
        output = item
        rand = random.random()
        vary = random.random() + .5
        if price > price_lower:
            if rand > .5 or price == 0:
                output += ' + ???'
            else:
                tmp, tmp_price = self.get_item(0, price)
                if tmp == '???':
                    output += f' + {math.ceil(price/10) * vary} PoKé'
                else:
                    output += f' + {tmp}'
        elif rand > .5:
            tmp = math.ceil(price/2 * vary)
            if tmp > 0:
                output += f' + {tmp} PoKé'
            else:
                output += f' + ???'
        return output

    def quest_output(self, garmets, client, difficulty, price_range) -> str:
        # get a random poke to deliver to/help/rescue/arrest/etc
        target_poke = self.get_poke(difficulty)
        item = (self.get_item(price_range[0]//4, int(price_range[1])))[0]

        # determine objective based on difficulty,
        # and reward based on the type of quest + suggested item
        # objective = get_quest(target_poke, difficulty)
        objective = random.choice(quests)
        reward = self.estimate_reward(garmets, price_range[0], price_range[1])

        # aggregate output
        output = f'__{random.choice(objective[0]).format(target = target_poke, item = item)}__\n' \
                 f'\t{random.choice(objective[1]).format(target = target_poke, item = item)}\n' \
                 f'\t{random.choice(objective[2]).format(target = target_poke, item = item)}\n'
        output += f'**Difficulty:** {difficulty}\n'
        output += f'**Client:** {client.title()}\n'
        output += f'**Reward:** {reward}'

        return output

    @app_commands.command(
        name='quest',
        description='Generate a simple quest-hook',
    )
    @app_commands.describe(
        number="How many? (up to 5)",
        rank="What rank?",
        pokemon="Optional client Pokémon list, separated by commas"
    )
    @app_commands.choices(
        number=[Choice(name=x, value=x) for x in range(1, 6)],
        rank=[Choice(name=x, value=x) for x in ['Any'] + ranks]
    )
    async def generate_quest_slash(self, inter, number: int = 1,
                                   rank: str = 'Any', pokemon: str = ''):
        if rank == 'Any':
            rank = self.bot.rank_dist()

        clients = [x.strip() for x in pokemon.split(',') if x.strip()]
        price = prices[ranks.index(rank)]
        msg = ''
        selected_clients = []

        # Explicit names are validated first to preserve private error messages.
        # Random quests can acknowledge before even selecting their clients.
        if clients:
            for _ in range(number):
                poke = random.choice(clients)
                direct = self.db.custom_query(
                    'SELECT name FROM pkmnStats WHERE lower(name)=lower(?)',
                    params=(poke,)
                )
                if direct:
                    poke = direct[0][0]
                else:
                    alias = self.bot.dictionary(poke.title())
                    corrected = self.db.custom_query(
                        'SELECT name FROM pkmnStats WHERE lower(name)=lower(?)',
                        params=(alias,)
                    )
                    if corrected:
                        poke = corrected[0][0]
                    else:
                        await inter.response.send_message(
                            f'`{poke}` was not recognized as a Pokémon.', ephemeral=True
                        )
                        return
                selected_clients.append(poke)

        await inter.response.defer()
        for index in range(number):
            await asyncio.sleep(0)
            poke = selected_clients[index] if clients else self.get_poke(rank)
            msg += '\n' + self.quest_output(False, poke, rank, (price, price)) + '\n'

        await self.bot.big_msg(inter, msg)

async def setup(bot):
    await bot.add_cog(Quests(bot))