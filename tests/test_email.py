from types import SimpleNamespace

import pytest

from hungercore.email import Email, EmailClient, EmailManager


@pytest.fixture
def mail():
    manager = EmailManager(api_token='token', account_id='account')
    sent = []
    result = SimpleNamespace(delivered=['a@example.com'], queued=[])

    def send(**payload):
        sent.append(payload)
        return result

    manager.client = SimpleNamespace(email_sending=SimpleNamespace(send=send))
    return SimpleNamespace(manager=manager, sent=sent, result=result)


def test_template_values_are_escaped(mail):
    html = mail.manager.render_template('restart', {
        'message': '<img src=x onerror=alert(1)>',
        'button_url': '"><script>',
    })

    assert '<img' not in html
    assert '<script>' not in html


@pytest.mark.parametrize('delivered, queued, expected', [
    (['a@example.com'], [], True),
    ([], ['a@example.com'], True),
    ([], [], False),
])
def test_queued_mail_counts_as_sent(mail, delivered, queued, expected):
    mail.result.delivered, mail.result.queued = delivered, queued
    client = EmailClient('HungerNet', 'noreply@example.com', mail.manager)

    assert client.send('subject', text='text', to='a@example.com') is expected


def test_sender_name_is_not_parsed_as_an_address(mail):
    EmailClient('Doe, J <x@evil.example>', 'noreply@example.com', mail.manager).send('s', text='t', to='a@example.com')

    assert mail.sent[0]['from_'] == {'address': 'noreply@example.com', 'name': 'Doe, J <x@evil.example>'}


def test_resending_an_email_renders_its_current_context(mail):
    sender = SimpleNamespace(name='HungerNet', address='noreply@example.com')
    email = Email('s', to='a@example.com', template='restart', template_ctx={'message': 'first'})
    mail.manager.send_email(sender, email)
    email.template_ctx = {'message': 'second'}
    mail.manager.send_email(sender, email)

    assert 'second' in mail.sent[1]['html']


def test_blank_recipients_are_dropped():
    assert Email('s', to=['a@example.com', ' ']).to == ['a@example.com']
