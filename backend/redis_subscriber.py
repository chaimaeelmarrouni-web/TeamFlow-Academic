"""Abonné optionnel à lancer dans un terminal séparé pour voir les événements."""
from .redis_service import client


def main() -> None:
    """Écoute les événements de tâches jusqu'à Ctrl+C; ce processus est séparé de l'API."""
    connection = client()
    if connection is None:
        print('Redis unavailable : installez redis-py pour lancer cet abonné.')
        return
    try:
        # Le subscribe maintient cette commande en attente dans ce processus de terminal.
        with connection.pubsub() as subscriber:
            subscriber.subscribe('tfa:task-events')
            print('Abonné au channel tfa:task-events. Arrêt : Ctrl+C.')
            for message in subscriber.listen():
                if message['type'] == 'message':
                    print(f"Événement reçu : {message['data']}")
    except KeyboardInterrupt:
        print('Abonné arrêté.')
    except Exception as error:
        print(f'Impossible de recevoir les événements : {error}')


if __name__ == '__main__':
    main()
