HANDLERS = {}

def register(types, handler):
    for typ in types if isinstance(types, (list, tuple, set)) else (types,):
        HANDLERS[typ] = handler

def reduce(config, events):
    from .types import GameState, InvalidEvent
    state = GameState(config=config)
    for event in events:
        if event.voided:
            continue
        handler = HANDLERS.get(event.type)
        if not handler:
            state.skipped.append(event.id)
            continue
        try:
            handler(state, event)
        except InvalidEvent:
            state.skipped.append(event.id)
    return state
