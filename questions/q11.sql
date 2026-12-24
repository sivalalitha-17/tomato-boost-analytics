select
    avg((status = 'cancelled')::int)        as cancelled_share,
    avg((status = 'payment_failed')::int)   as payment_failed_share
from fct_orders
