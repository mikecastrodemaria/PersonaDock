from utils.speech_format import emphasize_speech as f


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
