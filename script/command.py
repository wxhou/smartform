import os, sys
BASE_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
sys.path.append(BASE_DIR)
import click
import secrets
from sqlalchemy import select
from common.identicon import Identicon
from common.security import set_password
from app.utils.logger import logger
from app.extensions import session


@click.group()
@click.option('--debug/--no-debug', default=False)
def cli(debug):
    click.echo("Basedir is %s" % BASE_DIR)
    click.echo('Debug mode is %s' % ('on' if debug else 'off'))


@cli.command()
@click.option('--username', prompt=True, help='input username.')
@click.option('--password', prompt=True, hide_input=True,
                confirmation_prompt=True, help='input password.')
@click.option('--mobile', required=False, help='input mobile.')
def createsuperuser(username, password, mobile):
    from app.api.user.models import User

    click.echo('Initialized super user Start!')
    with session() as db:
        obj: User = db.scalars(select(User).where(User.status==0)).first()
        click.echo(obj)
        if obj:
            obj.password_hash = set_password(password)
            if obj.appkey is None:
                obj.appkey = secrets.token_hex(16)
            if obj.appsecret is None:
                obj.appsecret = secrets.token_urlsafe(64)
            _identicon = Identicon()
            _file_path = _identicon.generate(obj.appkey, 100)
            obj.avatar = "/upload/avatar/" + os.path.basename(_file_path)
            db.commit()
            click.echo('######Super User is Exists!######')
            return
        obj = User(
            username=username,
            mobile=mobile,
            role='admin',
            is_active=True
            )
        db.add(obj)
        db.flush()
        obj.appkey=secrets.token_hex(16)
        obj.appsecret=secrets.token_urlsafe(64)
        obj.password_hash = set_password(password)
        _identicon = Identicon()
        _file_path = _identicon.generate(obj.appkey, 100)
        obj.avatar = "/upload/avatar/" + os.path.basename(_file_path)
        db.commit()
        click.echo('######Super User is Created!######')


if __name__ == '__main__':
    cli()