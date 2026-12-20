"""Fábrica de bloqueadores: gera um APK vazio e assinado com o nome de pacote pedido, só com o Python.

O Android recusa instalar por cima um app assinado com outra chave, então o adware original não volta.
A chave é criada a cada execução e nunca é gravada: o bloqueador só pode ser removido, nunca atualizado.
"""
import hashlib
import io
import math
import secrets
import struct
import zipfile

VERSAO = "bloqueio"  # o versionName é como o programa reconhece um bloqueador


# ---------------------------------------------------------------- AndroidManifest.xml binário

def _pedaco(tipo, cabecalho, corpo):
    return struct.pack("<HHI", tipo, cabecalho, 8 + len(corpo)) + corpo


def _manifesto(pacote, rotulo):
    ids = [0x0101021b, 0x0101021c, 0x0101020c, 0x01010270, 0x01010001, 0x0101000c, 0x01010280]
    textos = ["versionCode", "versionName", "minSdkVersion", "targetSdkVersion", "label", "hasCode", "allowBackup"]

    def s(texto):
        if texto not in textos:
            textos.append(texto)
        return textos.index(texto)

    prefixo, ns = s("android"), s("http://schemas.android.com/apk/res/android")
    inteiro, logico = 0x10, 0x12
    nenhum = 0xFFFFFFFF

    def texto(nome, valor, espaco=ns):
        return struct.pack("<IIIHBBI", espaco, s(nome), s(valor), 8, 0, 3, s(valor))

    def numero(nome, valor, tipo=inteiro):
        return struct.pack("<IIIHBBI", ns, s(nome), nenhum, 8, 0, tipo, valor)

    def no(tipo, corpo):
        return _pedaco(tipo, 16, struct.pack("<II", 1, nenhum) + corpo)

    def abre(nome, atributos):
        return no(0x0102, struct.pack("<IIHHHHHH", nenhum, s(nome), 20, 20, len(atributos), 0, 0, 0)
                  + b"".join(atributos))

    def fecha(nome):
        return no(0x0103, struct.pack("<II", nenhum, s(nome)))

    # Dentro de cada elemento os atributos vão em ordem de id de recurso.
    arvore = b"".join([
        no(0x0100, struct.pack("<II", prefixo, ns)),
        abre("manifest", [numero("versionCode", 2000000000), texto("versionName", VERSAO),
                          texto("package", pacote, nenhum)]),
        abre("uses-sdk", [numero("minSdkVersion", 24), numero("targetSdkVersion", 34)]), fecha("uses-sdk"),
        abre("application", [texto("label", rotulo), numero("hasCode", 0, logico), numero("allowBackup", 0, logico)]),
        fecha("application"),
        fecha("manifest"),
        no(0x0101, struct.pack("<II", prefixo, ns)),
    ])

    dados, posicoes = b"", []
    for t in textos:
        posicoes.append(len(dados))
        u = t.encode("utf-16-le")
        dados += struct.pack("<H", len(u) // 2) + u + b"\0\0"
    dados += b"\0" * (-len(dados) % 4)
    conjunto = _pedaco(0x0001, 28, struct.pack("<IIIII", len(textos), 0, 0, 28 + 4 * len(textos), 0)
                       + struct.pack(f"<{len(posicoes)}I", *posicoes) + dados)
    mapa = _pedaco(0x0180, 8, struct.pack(f"<{len(ids)}I", *ids))
    return _pedaco(0x0003, 8, conjunto + mapa + arvore)


# ---------------------------------------------------------------- chave RSA e certificado

def _primo(bits):
    pequenos = [p for p in range(3, 2000, 2) if all(p % d for d in range(3, int(p ** .5) + 1, 2))]
    while True:
        n = secrets.randbits(bits) | (3 << (bits - 2)) | 1
        if any(n % p == 0 for p in pequenos) or math.gcd(n - 1, 65537) != 1:
            continue
        d, r = n - 1, 0
        while d % 2 == 0:
            d, r = d // 2, r + 1
        for _ in range(40):  # Miller-Rabin
            x = pow(secrets.randbelow(n - 3) + 2, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(r - 1):
                x = x * x % n
                if x == n - 1:
                    break
            else:
                break
        else:
            return n


def _chave():
    p, q = _primo(1024), _primo(1024)
    while p == q:
        q = _primo(1024)
    return p * q, pow(65537, -1, (p - 1) * (q - 1))


def _der(etiqueta, corpo):
    n = len(corpo)
    tamanho = bytes([n]) if n < 128 else bytes([0x80 | (n.bit_length() + 7) // 8]) + n.to_bytes(
        (n.bit_length() + 7) // 8, "big")
    return bytes([etiqueta]) + tamanho + corpo


def _seq(*itens):
    return _der(0x30, b"".join(itens))


def _int(n):
    return _der(0x02, n.to_bytes(n.bit_length() // 8 + 1, "big"))


def _assinar(dados, n, d):
    """RSASSA-PKCS1-v1_5 com SHA-256."""
    resumo = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(dados).digest()
    bloco = b"\0\1" + b"\xff" * (256 - len(resumo) - 3) + b"\0" + resumo
    return pow(int.from_bytes(bloco, "big"), d, n).to_bytes(256, "big")


def _certificado(n, d):
    algoritmo = _seq(bytes.fromhex("06092a864886f70d01010b"), b"\x05\x00")
    nome = _seq(_der(0x31, _seq(bytes.fromhex("0603550403"), _der(0x0C, b"bloqueio"))))
    validade = _seq(_der(0x17, b"250101000000Z"), _der(0x17, b"491231235959Z"))
    publica = _seq(_seq(bytes.fromhex("06092a864886f70d010101"), b"\x05\x00"),
                   _der(0x03, b"\0" + _seq(_int(n), _int(65537))))
    corpo = _seq(_int(secrets.randbits(63) + 1), algoritmo, nome, validade, nome, publica)
    return _seq(corpo, algoritmo, _der(0x03, b"\0" + _assinar(corpo, n, d))), publica


# ---------------------------------------------------------------- APK com assinatura v2

def _lp(dados):
    return struct.pack("<I", len(dados)) + dados


def _assinatura_v2(apk):
    """Insere o APK Signing Block entre as entradas do zip e o diretório central."""
    fim = len(apk) - 22  # zip sem comentário: o registro final tem 22 bytes
    central = struct.unpack("<I", apk[fim + 16:fim + 20])[0]
    partes = [apk[:central], apk[central:fim], apk[fim:]]
    pedacos = [hashlib.sha256(b"\xa5" + struct.pack("<I", len(t)) + t).digest()
               for parte in partes for t in (parte[i:i + 2 ** 20] for i in range(0, len(parte), 2 ** 20))]
    resumo = hashlib.sha256(b"\x5a" + struct.pack("<I", len(pedacos)) + b"".join(pedacos)).digest()

    n, d = _chave()
    certificado, publica = _certificado(n, d)
    rsa_sha256 = struct.pack("<I", 0x0103)
    assinado = _lp(_lp(rsa_sha256 + _lp(resumo))) + _lp(_lp(certificado)) + _lp(b"")
    signatario = _lp(assinado) + _lp(_lp(rsa_sha256 + _lp(_assinar(assinado, n, d)))) + _lp(publica)
    valor = _lp(_lp(signatario))
    par = struct.pack("<QI", 4 + len(valor), 0x7109871A) + valor
    tamanho = struct.pack("<Q", len(par) + 24)
    bloco = tamanho + par + tamanho + b"APK Sig Block 42"
    final = partes[2][:16] + struct.pack("<I", central + len(bloco)) + partes[2][20:]
    return partes[0] + bloco + partes[1] + final


def criar_bloqueador(pacote):
    """Devolve os bytes de um APK sem código, sem ícone e sem permissões com o nome `pacote`."""
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as z:
        z.writestr(zipfile.ZipInfo("AndroidManifest.xml"), _manifesto(pacote, f"Bloqueado: {pacote}"))
    return _assinatura_v2(memoria.getvalue())
