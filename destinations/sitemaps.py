from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from .models import Destination


class DestinationSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.7

    def items(self):
        return Destination.objects.filter(is_published=True)

    def location(self, obj):
        return reverse('destination_detail', kwargs={'slug': obj.slug})