from utils.speech_format import emphasize_speech as f, speech_to_html as h


def test_action_then_speech():
    assert f('*Elle pose son café.* "Ok, dix minutes."') == '*Elle pose son café.* **"Ok, dix minutes."**'


def test_speech_action_speech():
    assert f('Bonjour. *Elle sourit.* Entrez.') == '**Bonjour.** *Elle sourit.* **Entrez.**'


def test_only_action_and_system_notice_untouched():
    assert f('*Elle réfléchit.*') == '*Elle réfléchit.*'
    assert f('*[Génération interrompue]*') == '*[Génération interrompue]*'


def test_existing_bold_not_doubled():
    assert f('Je suis **vraiment** sûre.') == '**Je suis vraiment sûre.**'


def test_punctuation_only_segment_not_bolded():
    assert f('*Elle rit*. *Puis se tait.*') == '*Elle rit*. *Puis se tait.*'


def test_multiline_and_list_prefix():
    assert f('Oui.\n\n- un point\n*Elle part.*') == '**Oui.**\n\n- **un point**\n*Elle part.*'


def test_streaming_unclosed_action_left_alone():
    assert f('Bonjour. *Elle sou') == '**Bonjour.** *Elle sou'
    assert f('*Elle pose son') == '*Elle pose son'


def test_code_and_empty_untouched():
    assert f('') == ''
    assert f('voici `x = 1`') == 'voici `x = 1`'


def test_punctuation_glued_to_action_stays_outside_bold():
    assert f('Essaie *merci*, *blague*, ou autre (*vite*) ok.') == \
        '**Essaie** *merci*, *blague*, **ou autre** (*vite*) **ok.**'


def test_no_double_star_touching_single_star():
    out = f('*Elle rit*"Ok" dit-elle*puis part*')
    assert '***' not in out


def test_html_speech_bold_action_italic():
    assert h('*Elle sourit.* "Ok."\nEntrez.') == \
        '<em>Elle sourit.</em> <strong>"Ok."</strong><br><strong>Entrez.</strong>'


def test_html_escapes_markup():
    out = h('<script>alert(1)</script> *<b>x</b>*')
    assert '<script' not in out and '<b>' not in out and '&lt;script&gt;' in out


def test_html_user_message_not_bolded():
    assert h('Bonjour *vraiment* <i>', emphasize=False) == 'Bonjour <em>vraiment</em> &lt;i&gt;'
