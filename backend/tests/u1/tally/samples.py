"""Made-up exports in the shape Tally writes them, with its odd characters and undeclared prefixes."""

from __future__ import annotations


def stock(*items: tuple[str, str]) -> bytes:
    rows = "".join(
        f"<DSPACCNAME><DSPDISPNAME>{name}</DSPDISPNAME></DSPACCNAME>\r\n"
        f"<DSPSTKINFO><DSPSTKCL><DSPCLQTY>{quantity}</DSPCLQTY><DSPCLRATE>62.00</DSPCLRATE>"
        "<DSPCLAMTA>-620.00</DSPCLAMTA></DSPSTKCL></DSPSTKINFO>\r\n"
        for name, quantity in items
    )
    return f"<ENVELOPE>\r\n{rows}</ENVELOPE>".encode()


def entry(item: str, quantity: str, due: str = "15-Jan-2026", kind: str = "ALL") -> str:
    return (
        f"<{kind}INVENTORYENTRIES.LIST><STOCKITEMNAME>{item}</STOCKITEMNAME><RATE>62.00/Nos</RATE>"
        f"<ACTUALQTY> {quantity}</ACTUALQTY><BILLEDQTY> {quantity}</BILLEDQTY>"
        f'<BATCHALLOCATIONS.LIST><ORDERDUEDATE JD="46036" P="{due}">{due}</ORDERDUEDATE>'
        f"</BATCHALLOCATIONS.LIST></{kind}INVENTORYENTRIES.LIST>"
    )


def voucher(
    *entries: str,
    party: str = "Zenith",
    reference: str = "Z-1",
    day: str = "20260105",
    kind: str = "Sales Order",
    extra: str = "",
) -> str:
    return (
        f'<TALLYMESSAGE xmlns:UDF="TallyUDF"><VOUCHER VCHTYPE="{kind}" ACTION="Create">'
        f"<DATE>{day}</DATE><VOUCHERTYPENAME>{kind}</VOUCHERTYPENAME>"
        f"<REFERENCE>{reference}</REFERENCE><VOUCHERNUMBER>17</VOUCHERNUMBER>"
        f"<PARTYLEDGERNAME>{party}</PARTYLEDGERNAME><GUID>&#4; Not Applicable</GUID>"
        f"<ISCANCELLED>No</ISCANCELLED>{extra}{''.join(entries)}"
        "<UDF:_UDF_788.LIST>x</UDF:_UDF_788.LIST></VOUCHER></TALLYMESSAGE>"
    )


def vouchers(*found: str) -> bytes:
    text = (
        "<ENVELOPE><HEADER><TALLYREQUEST>Import Data</TALLYREQUEST></HEADER><BODY><IMPORTDATA>"
        f"<REQUESTDATA>{''.join(found)}</REQUESTDATA></IMPORTDATA></BODY></ENVELOPE>"
    )
    return text.encode("utf-16")
