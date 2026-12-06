#!/usr/bin/env python3
"""python3 agenda/test_postar.py"""
import datetime
import postar

H = datetime.timedelta(hours=1)
BASE = datetime.datetime(2026, 12, 7, 19, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-3)))


def item(id, quando):
    return {'id': id, 'quando': quando.isoformat(), 'tipo': 'story', 'imagens': ['x.jpg']}


grade = [item('futuro', BASE + H), item('na-hora', BASE), item('ja-saiu', BASE), item('atrasado', BASE - 7 * H),
         item('quase-atrasado', BASE - 5 * H)]
a_postar, atrasados = postar.devidos(grade, {'ja-saiu'}, BASE)
assert [i['id'] for i in a_postar] == ['quase-atrasado', 'na-hora'], a_postar   # em ordem de hora
assert [i['id'] for i in atrasados] == ['atrasado'], atrasados
# fuso: 19:00 -03:00 é 22:00 UTC, então às 21:59 UTC ainda não é hora
assert postar.devidos([item('a', BASE)], set(), BASE.astimezone(datetime.timezone.utc) - datetime.timedelta(minutes=1)) == ([], [])
# exatamente 6 h ainda posta; 6 h e 1 s já pula
assert postar.devidos([item('a', BASE)], set(), BASE + 6 * H)[0]
assert postar.devidos([item('a', BASE)], set(), BASE + 6 * H + datetime.timedelta(seconds=1))[1]
print('ok')
